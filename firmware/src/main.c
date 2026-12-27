/*
 * SPDX-License-Identifier: Apache-2.0
 *
 * Stenoask firmware for Seeed Studio XIAO nRF52840 Sense.
 * Presents a composite USB device (UAC2 16 kHz mono microphone + HID keyboard).
 */

#include "app.h"

#include <zephyr/device.h>
#include <zephyr/drivers/gpio.h>
#include <zephyr/kernel.h>
#include <zephyr/logging/log.h>
#include <zephyr/usb/usbd.h>

LOG_MODULE_REGISTER(stenoask, LOG_LEVEL_INF);

static const struct gpio_dt_spec led_ptt = GPIO_DT_SPEC_GET(DT_ALIAS(led0), gpios);
static const struct gpio_dt_spec led_stream = GPIO_DT_SPEC_GET(DT_ALIAS(led1), gpios);
static const struct gpio_dt_spec led_usb = GPIO_DT_SPEC_GET(DT_ALIAS(led2), gpios);

static const char *const usbd_blocklist[] = {
	"dfu_dfu",
	NULL,
};

USBD_DEVICE_DEFINE(stenoask_usbd,
		   DEVICE_DT_GET(DT_NODELABEL(zephyr_udc0)),
		   CONFIG_STENOASK_USB_VID,
		   CONFIG_STENOASK_USB_PID);

USBD_DESC_LANG_DEFINE(stenoask_lang);
USBD_DESC_MANUFACTURER_DEFINE(stenoask_mfr, "Stenoask");
USBD_DESC_PRODUCT_DEFINE(stenoask_product, "Stenoask Microphone");
IF_ENABLED(CONFIG_HWINFO, (USBD_DESC_SERIAL_NUMBER_DEFINE(stenoask_sn)));

USBD_DESC_CONFIG_DEFINE(fs_cfg_desc, "FS Configuration");
USBD_CONFIGURATION_DEFINE(stenoask_fs_config, 0, 125, &fs_cfg_desc);

void stenoask_set_led_usb(bool on)
{
	if (gpio_is_ready_dt(&led_usb)) {
		(void)gpio_pin_set_dt(&led_usb, on ? 1 : 0);
	}
}

void stenoask_set_led_streaming(bool on)
{
	if (gpio_is_ready_dt(&led_stream)) {
		(void)gpio_pin_set_dt(&led_stream, on ? 1 : 0);
	}
}

void stenoask_set_led_ptt(bool on)
{
	if (gpio_is_ready_dt(&led_ptt)) {
		(void)gpio_pin_set_dt(&led_ptt, on ? 1 : 0);
	}
}

static void init_leds(void)
{
	const struct gpio_dt_spec leds[] = { led_ptt, led_stream, led_usb };

	for (size_t i = 0; i < ARRAY_SIZE(leds); i++) {
		if (gpio_is_ready_dt(&leds[i])) {
			(void)gpio_pin_configure_dt(&leds[i], GPIO_OUTPUT_INACTIVE);
		}
	}
}

static void usbd_msg_cb(struct usbd_context *const ctx,
			const struct usbd_msg *const msg)
{
	LOG_INF("USBD event: %s", usbd_msg_type_string(msg->type));

	switch (msg->type) {
	case USBD_MSG_CONFIGURATION:
		stenoask_set_led_usb(msg->status != 0);
		break;
	case USBD_MSG_RESET:
		stenoask_set_led_usb(false);
		stenoask_audio_on_usb_resume();
		break;
	case USBD_MSG_SUSPEND:
		stenoask_set_led_usb(false);
		stenoask_audio_on_usb_suspend();
		break;
	case USBD_MSG_RESUME:
		stenoask_set_led_usb(true);
		stenoask_audio_on_usb_resume();
		stenoask_hid_on_usb_resume();
		break;
	case USBD_MSG_VBUS_READY:
		if (usbd_can_detect_vbus(ctx) && usbd_enable(ctx) != 0) {
			LOG_ERR("Failed to enable USB on VBUS ready");
		}
		break;
	case USBD_MSG_VBUS_REMOVED:
		stenoask_set_led_usb(false);
		stenoask_set_led_streaming(false);
		if (usbd_can_detect_vbus(ctx) && usbd_disable(ctx) != 0) {
			LOG_ERR("Failed to disable USB on VBUS removed");
		}
		break;
	default:
		break;
	}
}

static int init_usb_device(void)
{
	int ret;

	ret = usbd_add_descriptor(&stenoask_usbd, &stenoask_lang);
	if (ret < 0) {
		return ret;
	}

	ret = usbd_add_descriptor(&stenoask_usbd, &stenoask_mfr);
	if (ret < 0) {
		return ret;
	}

	ret = usbd_add_descriptor(&stenoask_usbd, &stenoask_product);
	if (ret < 0) {
		return ret;
	}

	IF_ENABLED(CONFIG_HWINFO, (
		ret = usbd_add_descriptor(&stenoask_usbd, &stenoask_sn);
		if (ret < 0) {
			return ret;
		}
	))

	ret = usbd_add_configuration(&stenoask_usbd, USBD_SPEED_FS,
				     &stenoask_fs_config);
	if (ret < 0) {
		return ret;
	}

	ret = usbd_register_all_classes(&stenoask_usbd, USBD_SPEED_FS, 1,
					usbd_blocklist);
	if (ret < 0) {
		return ret;
	}

	/* Composite device with IADs (UAC2 + HID). */
	usbd_device_set_code_triple(&stenoask_usbd, USBD_SPEED_FS,
				    USB_BCC_MISCELLANEOUS, 0x02, 0x01);

	ret = usbd_msg_register_cb(&stenoask_usbd, usbd_msg_cb);
	if (ret < 0) {
		return ret;
	}

	ret = usbd_init(&stenoask_usbd);
	if (ret < 0) {
		return ret;
	}

	if (!usbd_can_detect_vbus(&stenoask_usbd)) {
		ret = usbd_enable(&stenoask_usbd);
		if (ret < 0) {
			return ret;
		}
	}

	return 0;
}

int main(void)
{
	int ret;

	init_leds();

	ret = stenoask_hid_init();
	if (ret < 0) {
		LOG_ERR("HID init failed (%d)", ret);
		stenoask_set_led_ptt(true);
		return ret;
	}

	ret = stenoask_audio_init();
	if (ret < 0) {
		LOG_ERR("Audio init failed (%d)", ret);
		stenoask_set_led_ptt(true);
		return ret;
	}

	ret = init_usb_device();
	if (ret < 0) {
		LOG_ERR("USB init failed (%d)", ret);
		stenoask_set_led_ptt(true);
		return ret;
	}

	LOG_INF("Stenoask firmware ready");
	return 0;
}
