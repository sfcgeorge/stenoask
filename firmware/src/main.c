/*
 * Placeholder firmware for Seeed Studio XIAO nRF52840 Sense.
 * Blinks the onboard red LED (led0) to verify CI builds and UF2 flashing.
 */

#include <zephyr/drivers/gpio.h>
#include <zephyr/kernel.h>

#define BLINK_INTERVAL_MS 500

static const struct gpio_dt_spec led = GPIO_DT_SPEC_GET(DT_ALIAS(led0), gpios);

int main(void)
{
	if (!gpio_is_ready_dt(&led)) {
		return 0;
	}

	if (gpio_pin_configure_dt(&led, GPIO_OUTPUT_ACTIVE) < 0) {
		return 0;
	}

	while (1) {
		(void)gpio_pin_toggle_dt(&led);
		k_msleep(BLINK_INTERVAL_MS);
	}

	return 0;
}
