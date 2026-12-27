/*
 * SPDX-License-Identifier: Apache-2.0
 *
 * USB HID keyboard interface for push-to-talk hotkey (F13 by default).
 */

#include "app.h"

#include <string.h>

#include <zephyr/device.h>
#include <zephyr/drivers/gpio.h>
#include <zephyr/input/input.h>
#include <zephyr/kernel.h>
#include <zephyr/logging/log.h>
#include <zephyr/sys/atomic.h>
#include <zephyr/usb/usbd.h>
#include <zephyr/usb/class/usbd_hid.h>

LOG_MODULE_REGISTER(stenoask_hid, LOG_LEVEL_INF);

/*
 * Standard 8-byte boot-compatible keyboard report descriptor with Usage Maximum
 * extended to 0x73 (F24) so macOS recognizes F13 (0x68) through F24 (0x73).
 */
static const uint8_t hid_kbd_report_desc[] = {
	HID_USAGE_PAGE(HID_USAGE_GEN_DESKTOP),
	HID_USAGE(HID_USAGE_GEN_DESKTOP_KEYBOARD),
	HID_COLLECTION(HID_COLLECTION_APPLICATION),
		HID_USAGE_PAGE(HID_USAGE_GEN_DESKTOP_KEYPAD),
		HID_USAGE_MIN8(0xE0),
		HID_USAGE_MAX8(0xE7),
		HID_LOGICAL_MIN8(0),
		HID_LOGICAL_MAX8(1),
		HID_REPORT_SIZE(1),
		HID_REPORT_COUNT(8),
		HID_INPUT(0x02),
		HID_REPORT_SIZE(8),
		HID_REPORT_COUNT(1),
		HID_INPUT(0x03),
		HID_REPORT_SIZE(1),
		HID_REPORT_COUNT(5),
		HID_USAGE_PAGE(HID_USAGE_GEN_LEDS),
		HID_USAGE_MIN8(1),
		HID_USAGE_MAX8(5),
		HID_OUTPUT(0x02),
		HID_REPORT_SIZE(3),
		HID_REPORT_COUNT(1),
		HID_OUTPUT(0x03),
		HID_REPORT_SIZE(8),
		HID_REPORT_COUNT(6),
		HID_LOGICAL_MIN8(0),
		HID_LOGICAL_MAX8(0x73),
		HID_USAGE_PAGE(HID_USAGE_GEN_DESKTOP_KEYPAD),
		HID_USAGE_MIN8(0),
		HID_USAGE_MAX8(0x73),
		HID_INPUT(0x00),
	HID_END_COLLECTION,
};

enum kb_report_idx {
	KB_MOD_KEY = 0,
	KB_RESERVED,
	KB_KEY_CODE1,
	KB_KEY_CODE2,
	KB_KEY_CODE3,
	KB_KEY_CODE4,
	KB_KEY_CODE5,
	KB_KEY_CODE6,
	KB_REPORT_COUNT,
};

static const struct device *const hid_dev = DEVICE_DT_GET_ONE(zephyr_hid_device);
static const struct gpio_dt_spec ptt_gpio = GPIO_DT_SPEC_GET(DT_NODELABEL(ptt_button), gpios);

UDC_STATIC_BUF_DEFINE(kb_report, KB_REPORT_COUNT);
static atomic_t ptt_pressed;
static atomic_t ptt_release_seq;
static atomic_t hid_ready;
static atomic_t hid_in_flight;
static atomic_t hid_report_dirty;
static uint32_t kb_idle_duration;

static void hid_report_work_handler(struct k_work *work)
{
	ARG_UNUSED(work);

	if (!atomic_get(&hid_ready)) {
		return;
	}

	if (!atomic_cas(&hid_in_flight, 0, 1)) {
		return;
	}

	if (!atomic_cas(&hid_report_dirty, 1, 0)) {
		atomic_set(&hid_in_flight, 0);
		return;
	}

	memset(kb_report, 0, KB_REPORT_COUNT);
	if (atomic_get(&ptt_pressed)) {
		kb_report[KB_KEY_CODE1] = CONFIG_STENOASK_PTT_KEYCODE;
	}

	int ret = hid_device_submit_report(hid_dev, KB_REPORT_COUNT, kb_report);
	if (ret < 0) {
		LOG_WRN("HID submit report deferred (%d)", ret);
		atomic_set(&hid_report_dirty, 1);
		atomic_set(&hid_in_flight, 0);
	}
}

static K_WORK_DEFINE(hid_report_work, hid_report_work_handler);

static void hid_schedule_report(void)
{
	atomic_set(&hid_report_dirty, 1);
	k_work_submit(&hid_report_work);
}

static void ptt_input_cb(struct input_event *evt, void *user_data)
{
	ARG_UNUSED(user_data);

	if (evt->type != INPUT_EV_KEY || evt->code != INPUT_KEY_0) {
		return;
	}

	bool pressed = (evt->value != 0);

	if (!pressed) {
		atomic_inc(&ptt_release_seq);
	}
	atomic_set(&ptt_pressed, pressed ? 1 : 0);
	stenoask_set_led_ptt(pressed);
	hid_schedule_report();
}

INPUT_CALLBACK_DEFINE(DEVICE_DT_GET(DT_NODELABEL(ptt_keys)), ptt_input_cb, NULL);

static void hid_iface_ready(const struct device *dev, const bool ready)
{
	LOG_INF("HID device %s %s", dev->name, ready ? "ready" : "not ready");
	atomic_set(&hid_ready, ready ? 1 : 0);

	if (ready) {
		atomic_set(&hid_in_flight, 0);
		if (atomic_get(&ptt_pressed) || atomic_get(&hid_report_dirty)) {
			hid_schedule_report();
		}
	} else {
		atomic_set(&hid_in_flight, 0);
	}
}

static void hid_input_report_done(const struct device *dev,
				  const uint8_t *const report)
{
	ARG_UNUSED(dev);
	ARG_UNUSED(report);

	atomic_set(&hid_in_flight, 0);
	if (atomic_get(&hid_report_dirty)) {
		k_work_submit(&hid_report_work);
	}
}

static int hid_get_report(const struct device *dev, const uint8_t type,
			  const uint8_t id, const uint16_t len,
			  uint8_t *const buf)
{
	ARG_UNUSED(dev);
	ARG_UNUSED(id);

	if (type != HID_REPORT_TYPE_INPUT || len < KB_REPORT_COUNT) {
		return -ENOTSUP;
	}

	memset(buf, 0, KB_REPORT_COUNT);
	if (atomic_get(&ptt_pressed)) {
		buf[KB_KEY_CODE1] = CONFIG_STENOASK_PTT_KEYCODE;
	}

	return KB_REPORT_COUNT;
}

static int hid_verify_set_report(const struct device *dev, const uint8_t type,
				 const uint8_t id, const uint16_t len)
{
	ARG_UNUSED(dev);

	if (type != HID_REPORT_TYPE_OUTPUT || id != 0U || len != 1U) {
		return -ENOTSUP;
	}

	return 0;
}

static int hid_set_report(const struct device *dev, const uint8_t type,
			  const uint8_t id, const uint16_t len,
			  const uint8_t *const buf)
{
	ARG_UNUSED(dev);
	ARG_UNUSED(id);
	ARG_UNUSED(len);
	ARG_UNUSED(buf);

	if (type != HID_REPORT_TYPE_OUTPUT) {
		return -ENOTSUP;
	}

	return 0;
}

static void hid_set_idle(const struct device *dev, const uint8_t id,
			 const uint32_t duration)
{
	ARG_UNUSED(dev);
	ARG_UNUSED(id);
	kb_idle_duration = duration;
}

static uint32_t hid_get_idle(const struct device *dev, const uint8_t id)
{
	ARG_UNUSED(dev);
	ARG_UNUSED(id);
	return kb_idle_duration;
}

static void hid_set_protocol(const struct device *dev, const uint8_t proto)
{
	ARG_UNUSED(dev);
	LOG_INF("HID protocol set to %s",
		proto == 0U ? "Boot" : "Report");
}

static struct hid_device_ops hid_kbd_ops = {
	.iface_ready = hid_iface_ready,
	.input_report_done = hid_input_report_done,
	.get_report = hid_get_report,
	.verify_set_report = hid_verify_set_report,
	.set_report = hid_set_report,
	.set_idle = hid_set_idle,
	.get_idle = hid_get_idle,
	.set_protocol = hid_set_protocol,
};

bool stenoask_hid_is_ptt_pressed(void)
{
	return atomic_get(&ptt_pressed) != 0;
}

uint32_t stenoask_hid_ptt_release_seq(void)
{
	return (uint32_t)atomic_get(&ptt_release_seq);
}

void stenoask_hid_on_usb_resume(void)
{
	if (atomic_get(&hid_report_dirty)) {
		k_work_submit(&hid_report_work);
	}
}

int stenoask_hid_init(void)
{
	int ret;

	if (!device_is_ready(hid_dev)) {
		LOG_ERR("HID device not ready");
		return -ENODEV;
	}

	/* Sample initial PTT pin level in case the button is held at boot. */
	if (gpio_is_ready_dt(&ptt_gpio)) {
		int level = gpio_pin_get_dt(&ptt_gpio);

		if (level > 0) {
			atomic_set(&ptt_pressed, 1);
			atomic_set(&hid_report_dirty, 1);
			stenoask_set_led_ptt(true);
		}
	}

	ret = hid_device_register(hid_dev,
				  hid_kbd_report_desc,
				  sizeof(hid_kbd_report_desc),
				  &hid_kbd_ops);
	if (ret < 0) {
		LOG_ERR("Failed to register HID device (%d)", ret);
		return ret;
	}

	LOG_INF("HID keyboard initialized (PTT keycode: 0x%02x)",
		CONFIG_STENOASK_PTT_KEYCODE);
	return 0;
}
