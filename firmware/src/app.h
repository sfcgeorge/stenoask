/*
 * SPDX-License-Identifier: Apache-2.0
 */

#ifndef STENOASK_APP_H_
#define STENOASK_APP_H_

#include <stdbool.h>
#include <stdint.h>

int stenoask_audio_init(void);
void stenoask_audio_on_usb_suspend(void);
void stenoask_audio_on_usb_resume(void);
int stenoask_hid_init(void);
bool stenoask_hid_is_ptt_pressed(void);
uint32_t stenoask_hid_ptt_release_seq(void);
void stenoask_hid_on_usb_resume(void);

void stenoask_set_led_usb(bool on);
void stenoask_set_led_streaming(bool on);
void stenoask_set_led_ptt(bool on);

#endif /* STENOASK_APP_H_ */
