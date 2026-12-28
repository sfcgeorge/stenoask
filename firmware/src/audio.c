/*
 * SPDX-License-Identifier: Apache-2.0
 *
 * PDM microphone capture (nRF52840 DMIC) -> lock-free SPSC ring buffer ->
 * asynchronous USB Audio Class 2.0 (16 kHz, 16-bit mono) ISO IN stream.
 */

#include "app.h"

#include <string.h>

#include <zephyr/audio/dmic.h>
#include <zephyr/device.h>
#include <zephyr/kernel.h>
#include <zephyr/logging/log.h>
#include <zephyr/sys/atomic.h>
#include <zephyr/sys/ring_buffer.h>
#include <zephyr/usb/usbd.h>
#include <zephyr/usb/class/usbd_uac2.h>

LOG_MODULE_REGISTER(stenoask_audio, LOG_LEVEL_INF);

#define MIC_IN_TERMINAL_ID UAC2_ENTITY_ID(DT_NODELABEL(in_terminal))

#define SAMPLE_RATE_HZ     16000U
#define SAMPLE_BIT_WIDTH   16U
#define NUM_CHANNELS       1U
#define BYTES_PER_SAMPLE   (SAMPLE_BIT_WIDTH / 8U)

/* PDM DMA block size: 2 ms of 16 kHz 16-bit mono audio = 32 samples = 64 bytes. */
#define DMIC_BLOCK_SAMPLES 32U
#define DMIC_BLOCK_BYTES   (DMIC_BLOCK_SAMPLES * BYTES_PER_SAMPLE * NUM_CHANNELS)
#define DMIC_BLOCK_COUNT   8U

/* USB Full-Speed ISO IN packet sizes (asynchronous: nominal 16 +/- 1 samples/ms). */
#define USB_NOMINAL_SAMPLES 16U
#define USB_MIN_SAMPLES     (USB_NOMINAL_SAMPLES - 1U)
#define USB_MAX_SAMPLES     (USB_NOMINAL_SAMPLES + 1U)
#define USB_NOMINAL_BYTES   (USB_NOMINAL_SAMPLES * BYTES_PER_SAMPLE)
#define USB_MIN_BYTES       (USB_MIN_SAMPLES * BYTES_PER_SAMPLE)
#define USB_MAX_BYTES       (USB_MAX_SAMPLES * BYTES_PER_SAMPLE)

#define USB_TX_SLAB_BLOCKS  6U

/*
 * Ring buffer watermarks for proportional rate matching (~6 ms target latency).
 * Deadband (HIGH - LOW = 128 B) is 2x DMIC_BLOCK_BYTES so normal 2 ms DMA
 * bursts do not cause +/-1 sample oscillation.
 */
#define AUDIO_RB_SIZE         1024U
#define AUDIO_RB_TARGET_BYTES (6U * USB_NOMINAL_BYTES)
#define AUDIO_RB_HIGH_BYTES   (8U * USB_NOMINAL_BYTES)
#define AUDIO_RB_LOW_BYTES    (4U * USB_NOMINAL_BYTES)

K_MEM_SLAB_DEFINE_STATIC(dmic_mem_slab, DMIC_BLOCK_BYTES, DMIC_BLOCK_COUNT, 4);
K_MEM_SLAB_DEFINE_STATIC(usb_tx_slab,
			 ROUND_UP(USB_MAX_BYTES, UDC_BUF_GRANULARITY),
			 USB_TX_SLAB_BLOCKS,
			 UDC_BUF_ALIGN);

RING_BUF_DECLARE(audio_rb, AUDIO_RB_SIZE);

static const struct device *const dmic_dev = DEVICE_DT_GET(DT_ALIAS(dmic0));
static const struct device *const uac2_dev = DEVICE_DT_GET(DT_NODELABEL(uac2_mic));

static atomic_t mic_streaming;
static atomic_t usb_suspended;
static atomic_t stream_gen;
static atomic_t rb_primed;
static K_SEM_DEFINE(mic_state_sem, 0, 1);

static inline bool audio_should_capture(void)
{
	return atomic_get(&mic_streaming) && !atomic_get(&usb_suspended);
}

void stenoask_audio_on_usb_suspend(void)
{
	atomic_set(&usb_suspended, 1);
	atomic_set(&rb_primed, 0);
	atomic_inc(&stream_gen);
	stenoask_set_led_streaming(false);
	k_sem_give(&mic_state_sem);
}

void stenoask_audio_on_usb_resume(void)
{
	atomic_set(&usb_suspended, 0);
	atomic_set(&rb_primed, 0);
	atomic_inc(&stream_gen);
	stenoask_set_led_streaming(atomic_get(&mic_streaming) != 0);
	k_sem_give(&mic_state_sem);
}

static void uac2_terminal_update_cb(const struct device *dev, uint8_t terminal,
				    bool enabled, bool microframes,
				    void *user_data)
{
	ARG_UNUSED(dev);
	ARG_UNUSED(microframes);
	ARG_UNUSED(user_data);

	if (terminal != MIC_IN_TERMINAL_ID) {
		return;
	}

	LOG_INF("UAC2 microphone stream %s", enabled ? "enabled" : "disabled");
	atomic_set(&rb_primed, 0);
	atomic_inc(&stream_gen);
	atomic_set(&mic_streaming, enabled ? 1 : 0);
	stenoask_set_led_streaming(enabled && !atomic_get(&usb_suspended));
	k_sem_give(&mic_state_sem);
}

static void uac2_buf_release_cb(const struct device *dev, uint8_t terminal,
				void *buf, void *user_data)
{
	ARG_UNUSED(dev);
	ARG_UNUSED(user_data);

	if (terminal == MIC_IN_TERMINAL_ID && buf != NULL) {
		k_mem_slab_free(&usb_tx_slab, buf);
	}
}

static void uac2_sof_cb(const struct device *dev, void *user_data)
{
	ARG_UNUSED(user_data);
	void *tx_buf;
	uint32_t avail;
	uint16_t bytes_to_send;
	int ret;

	if (!audio_should_capture()) {
		return;
	}

	if (k_mem_slab_alloc(&usb_tx_slab, &tx_buf, K_NO_WAIT) != 0) {
		return;
	}

	avail = ring_buf_size_get(&audio_rb);

	if (!atomic_get(&rb_primed) || avail < USB_MIN_BYTES) {
		bytes_to_send = USB_NOMINAL_BYTES;
		memset(tx_buf, 0, bytes_to_send);
	} else {
		if (avail >= AUDIO_RB_HIGH_BYTES) {
			bytes_to_send = USB_MAX_BYTES;
		} else if (avail <= AUDIO_RB_LOW_BYTES) {
			bytes_to_send = USB_MIN_BYTES;
		} else {
			bytes_to_send = USB_NOMINAL_BYTES;
		}

		(void)ring_buf_get(&audio_rb, tx_buf, bytes_to_send);

		if (IS_ENABLED(CONFIG_STENOASK_PTT_MUTE) &&
		    !stenoask_hid_is_ptt_pressed()) {
			memset(tx_buf, 0, bytes_to_send);
		}
	}

	ret = usbd_uac2_send(dev, MIC_IN_TERMINAL_ID, tx_buf, bytes_to_send);
	if (ret < 0) {
		k_mem_slab_free(&usb_tx_slab, tx_buf);
	}
}

static const struct uac2_ops uac2_audio_ops = {
	.sof_cb = uac2_sof_cb,
	.terminal_update_cb = uac2_terminal_update_cb,
	.buf_release_cb = uac2_buf_release_cb,
};

static void audio_capture_thread(void *p1, void *p2, void *p3)
{
	ARG_UNUSED(p1);
	ARG_UNUSED(p2);
	ARG_UNUSED(p3);

	while (true) {
		if (!audio_should_capture()) {
			k_sem_take(&mic_state_sem, K_FOREVER);
			continue;
		}

		uint32_t gen = (uint32_t)atomic_get(&stream_gen);
		bool prev_block_pressed = stenoask_hid_is_ptt_pressed();
		uint32_t prev_release_seq = stenoask_hid_ptt_release_seq();

		/* Ensure any in-flight SOF consumer has seen rb_primed == 0. */
		atomic_set(&rb_primed, 0);
		k_msleep(2);
		ring_buf_reset(&audio_rb);

		if (!audio_should_capture() ||
		    (uint32_t)atomic_get(&stream_gen) != gen) {
			continue;
		}

		int ret = dmic_trigger(dmic_dev, DMIC_TRIGGER_START);
		if (ret < 0) {
			LOG_ERR("DMIC start failed (%d)", ret);
			k_msleep(50);
			continue;
		}

		/*
		 * Always complete at least one dmic_read() before stopping so
		 * nrfx_pdm reaches RUNNING (stopping during STARTING skips
		 * EVENTS_STOPPED and leaves dmic_nrfx_pdm wedged).
		 */
		do {
			void *buf;
			size_t size;

			ret = dmic_read(dmic_dev, 0, &buf, &size, 100);
			if (ret < 0) {
				if (audio_should_capture() &&
				    (uint32_t)atomic_get(&stream_gen) == gen) {
					LOG_WRN("DMIC read stalled/failed (%d), restarting",
						ret);
				}
				break;
			}

			if (!audio_should_capture() ||
			    (uint32_t)atomic_get(&stream_gen) != gen) {
				k_mem_slab_free(&dmic_mem_slab, buf);
				break;
			}

			if (IS_ENABLED(CONFIG_STENOASK_PTT_MUTE)) {
				bool pressed = stenoask_hid_is_ptt_pressed();
				uint32_t rel_seq = stenoask_hid_ptt_release_seq();

				/*
				 * Zero the block unless PTT was continuously held
				 * across the entire DMA capture window.
				 */
				if (!pressed || !prev_block_pressed ||
				    rel_seq != prev_release_seq) {
					memset(buf, 0, size);
				}
				prev_block_pressed = pressed;
				prev_release_seq = rel_seq;
			}

			if (ring_buf_space_get(&audio_rb) >= size) {
				(void)ring_buf_put(&audio_rb, buf, size);
			}

			k_mem_slab_free(&dmic_mem_slab, buf);

			if (!atomic_get(&rb_primed) &&
			    (uint32_t)atomic_get(&stream_gen) == gen &&
			    ring_buf_size_get(&audio_rb) >= AUDIO_RB_TARGET_BYTES) {
				atomic_set(&rb_primed, 1);
			}
		} while (audio_should_capture() &&
			 (uint32_t)atomic_get(&stream_gen) == gen);

		atomic_set(&rb_primed, 0);
		(void)dmic_trigger(dmic_dev, DMIC_TRIGGER_STOP);

		/* Wait for NRF_PDM_EVENT_STOPPED before draining queued blocks. */
		k_msleep(10);

		while (true) {
			void *buf;
			size_t size;

			if (dmic_read(dmic_dev, 0, &buf, &size, 0) < 0) {
				break;
			}
			k_mem_slab_free(&dmic_mem_slab, buf);
		}

		ring_buf_reset(&audio_rb);
	}
}

K_THREAD_DEFINE(audio_capture_tid, 1536, audio_capture_thread,
		NULL, NULL, NULL, K_PRIO_COOP(5), 0, 0);

int stenoask_audio_init(void)
{
	int ret;

	if (!device_is_ready(dmic_dev)) {
		LOG_ERR("DMIC device %s not ready", dmic_dev->name);
		return -ENODEV;
	}

	if (!device_is_ready(uac2_dev)) {
		LOG_ERR("UAC2 device %s not ready", uac2_dev->name);
		return -ENODEV;
	}

	struct pcm_stream_cfg stream = {
		.pcm_rate = SAMPLE_RATE_HZ,
		.pcm_width = SAMPLE_BIT_WIDTH,
		.block_size = DMIC_BLOCK_BYTES,
		.mem_slab = &dmic_mem_slab,
		.gain_db = CONFIG_STENOASK_MIC_GAIN_DB,
	};

	struct dmic_cfg cfg = {
		.io = {
			.min_pdm_clk_freq = 1000000,
			.max_pdm_clk_freq = 3200000,
			.min_pdm_clk_dc = 40,
			.max_pdm_clk_dc = 60,
		},
		.streams = &stream,
		.channel = {
			.req_num_streams = 1,
			.req_num_chan = NUM_CHANNELS,
			.req_chan_map_lo = dmic_build_channel_map(0, 0, PDM_CHAN_LEFT),
		},
	};

	ret = dmic_configure(dmic_dev, &cfg);
	if (ret < 0) {
		LOG_ERR("Failed to configure DMIC (%d)", ret);
		return ret;
	}

	usbd_uac2_set_ops(uac2_dev, &uac2_audio_ops, NULL);
	LOG_INF("Audio initialized: %u Hz, %u-bit mono, gain %d dB (PTT mute: %s)",
		SAMPLE_RATE_HZ, SAMPLE_BIT_WIDTH, CONFIG_STENOASK_MIC_GAIN_DB,
		IS_ENABLED(CONFIG_STENOASK_PTT_MUTE) ? "on" : "off");

	return 0;
}
