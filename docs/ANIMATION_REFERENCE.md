# ANIMATION REFERENCE (CHIBI ENGINE)

- **Cơ bản**: `idle`, `breathe`, `move`, `walk`, `run`, `enter`, `exit`, `bounce`, `jump`, `shake`, `tremble`, `tilt`, `rotate`, `fall`, `recover`, `sit`, `sleep`, `wake_up`, `bow`.
- **Đầu & Mặt**: `nod`, `shake_head`, `head_tilt`, `look_left`, `look_right`, `look_up`, `look_down`, `blink`, `talk`, `laugh`, `cry`, `gasp`, `set_emotion`.
- **Bàn tay**: `hand_raise`, `hand_lower`, `hand_move`, `hand_wave`, `hands_clasp`, `hand_to_chin`, `hand_to_mouth`, `hand_to_eye`, `hand_to_head`, `hand_reach`, `hand_hide`, `hand_show`, `hold_item`, `give_item`, `receive_item`, `drop_item`, `throw_item`.
- **Đặc biệt**: `surprise`, `panic`, `faint`, `disappear`, `appear`, `transform`, `teleport`, `magic_cast`, `float`, `glow`, `recoil`, `dodge`.
- **Custom Keyframes (`action: "keyframe"`)**: Hỗ trợ `x`, `y`, `scale_x`, `scale_y`, `rotation`, `opacity`, `visible`, `z_index`, `sprite`, `flip`, `tint`, `<layer>.<prop>` với easing `linear`, `ease_in`, `ease_out`, `ease_in_out`, `cubic`, `quad`, `back`, `bounce`, `elastic`, `step`, `bezier` và `loop`, `repeat`, `delay`, `ping_pong`, `hold`, `reverse`.

---

# VECTOR ENGINE REFERENCE (V4 – V10, ĐÃ XÁC MINH TỪ MÃ NGUỒN)

## 1. Character Poses (`v5/skeleton.py`)
- **Đứng & Biểu cảm**: `idle`, `static`, `standing`, `standing_talk`, `facing_front`, `facing_back`, `side_left`, `side_right`, `three_quarter_left`, `three_quarter_right`, `thinking`, `observing`, `looking_around`, `looking_up`, `looking_down`, `pointing`, `waving`, `hand_waving`, `hands_on_hips`, `crossed_arms`, `shrug`, `shrugging`, `facepalm`, `celebrating`, `jumping`, `disappointed`, `worried`, `frustrated`, `focused`, `nodding`, `head_shake`, `leaning_forward`, `leaning_back`, `turn_around`, `talking`.
- **Di chuyển**: `walking`, `start_walk`, `idle_to_walk`, `stop_walk`, `walk_to_idle`, `slow_walk`, `confident_walk`, `sad_walk`, `tired_walk`, `running`, `walk_carrying`, `walk_with_bag`, `walk_with_book`, `walk_with_cup`, `walk_with_phone`.
- **Ngồi & Làm việc**: `sitting`, `sitting_down`, `sitting_relaxed`, `sitting_talk`, `sitting_work`, `sitting_phone`, `sofa_relax`, `sofa_watch_tv`, `sofa_recline`, `sofa_phone`, `typing`, `using_mouse`, `using_phone`, `working`, `writing`, `reading`, `eating`, `drinking`, `phone_call`.
- **Giường & Ngủ**: `sleeping`, `sleeping_on_back`, `sleeping_on_side`, `lying`, `lying_on_back`, `lying_on_side`, `lying_on_stomach`, `lying_on_sofa`, `lying_with_phone`, `lying_with_phone_two_hands`, `lying_with_book`, `reclining_on_bed`, `resting_on_bed`, `sitting_on_bed`, `getting_out_of_bed`, `waking_up`, `yawning`, `stretching`, `stretching_in_bed`, `rub_eyes`, `checking_phone`, `dismiss_alarm`.
- **Cầm nắm & Tương tác**: `holding_phone`, `holding_book`, `holding_cup`, `reaching`, `reaching_forward`, `bending_down`, `exercising`.

## 2. Reusable Animation Clips (`character.clip` trong `v5/skeleton.py`)
`morning_wake_yawn`, `check_and_dismiss_phone`, `idle_breathe_blink`, `walk_and_stop`, `head_nod_agree`, `thinking_ponder`.

## 3. Expressions (`timeline.py`)
`neutral`, `happy`, `sad`, `angry`, `surprised`, `smug`, `tired`, `worried`, `talking`, `laughing`.

## 4. Hand Gestures (`v5/hands.py`)
`relaxed_hand`, `open_palm`, `closed_fist`, `loose_fist`, `pointing`, `waving`, `thumbs_up`, `hand_on_hip`, `chin_rest`, `writing_grip`, `keyboard_rest`, `keyboard_press`, `mouse_grip`, `phone_grip`, `phone_tap`, `cup_grip`, `book_grip`, `spoon_grip`, `pickup_grip`, `supporting_hand`, `walk_fist`, `talking_gesture`, `open_hand`, `fist`, `thumbs_down`, `holding`, `gripping`, `pinch`, `typing`, `writing`, `touching`, `palm_up`, `palm_down`, `resting_on_table`, `hand_on_table`, `using_mouse`, `hand_on_mouse`, `peace`, `mitten`, `hidden_hand`, `resting_hand`, `holding_phone`, `holding_book`, `holding_cup`, `holding_cup_handle`, `holding_cup_body`, `holding_pen`, `supporting_head`, `hand_in_pocket`, `talking`, `speaking`, `chong_hong`, `chong_cam`, `holding_spoon`, `pickup`.

## 5. Interactions & Vector Props (`v6/interaction.py`, `v6/vector_props.py`)
- **Interactions**: `sit_on_chair`, `sit_on_sofa`, `sit_on_bed`, `lie_on_bed`, `stand_beside_table`, `hold_phone`, `hold_book`, `read_book`, `hold_cup`, `drink_cup`, `use_keyboard`, `use_computer`, `use_mouse`, `sit_at_desk`, `pick_up_object`, `put_down_object`, `open_door`, `walk_behind_object`, `walk_in_front_of_object`.
- **Vector Props (`prop_kind`)**: `vector_bed`, `vector_chair`, `vector_table`, `vector_sofa`, `vector_desk`, `vector_laptop`, `vector_desktop`, `vector_plant`, `vector_door`, `vector_tv`, `vector_cup`, `vector_clock`, `vector_window`, `vector_bedside_table`, `vector_phone`, `vector_book`.

## 6. Keyframe Properties (`v4/schema_v4.py`)
`x`, `y`, `scale`, `scale_x`, `scale_y`, `rotation`, `opacity`, `visible`, `color`, `fill`, `stroke`, `stroke_width`, `path_reveal`, `value`, `camera_x`, `camera_y`, `camera_zoom`, `zoom`, `pose`, `expression`, `facing`, `walk_speed`, `speed`, `head_rotation`, `torso_rotation`, `head_angle`, `torso_angle`, `head`, `torso`, `l_arm`, `r_arm`, `l_elbow`, `r_elbow`, `l_leg`, `r_leg`, `l_knee`, `r_knee`, `l_hand_target`, `r_hand_target`, `l_foot_target`, `r_foot_target`, `hand_gesture`, `l_hand_gesture`, `r_hand_gesture`, `depth_override`, `z_index`.

## 7. Camera, Transitions, VFX, Lighting, Motion Graphics, SFX
- **Camera Modes (`v8/camera_parallax.py`)**: `slow_zoom_in`, `slow_zoom_out`, `pan`, `tilt_up`, `tilt_down`, `dolly_in`, `dolly_out`, `camera_shake`, `handheld`, `orbit_2d`, `focus_pull`, `dynamic_focus`, `follow_target`, `smooth_tracking`, `whip_pan`, `multi_target_focus`, `cinematic_push_in`, `close_up`, `extreme_close_up`, `medium_shot`, `wide_shot`.
- **Transitions (`v8/transitions.py`)**: `cut`, `crossfade`, `dip_to_black`, `dip_to_white`, `flash`, `slide_left`, `slide_right`, `slide_up`, `slide_down`, `wipe`, `circle_reveal`, `iris_reveal`, `mask_reveal`, `zoom_in`, `zoom_out`, `whip_pan`, `blur_transition`, `spin_transition`, `push_transition`, `match_cut`, `glitch_transition`, `pixel_dissolve`, `radial_wipe`, `diagonal_wipe`.
- **Object Effects (`v8/object_fx.py`)**: `pop_in`, `pop_out`, `bounce_in`, `bounce_out`, `elastic_in`, `elastic_out`, `fade_in`, `fade_out`, `slide_in`, `slide_out`, `rotate_in`, `rotate_out`, `scale_in`, `scale_out`, `squash_and_stretch`, `floating`, `breathing`, `pulsing`, `shaking`, `vibrating`, `wobble`, `swinging`, `spinning`, `orbiting`, `blinking`, `glowing`, `flickering`, `path_reveal`, `stroke_reveal`, `mask_reveal`, `dissolve`, `particle_dissolve`, `morph`, `gravity_fall`, `bounce_floor`, `domino_topple`.
- **Easings & Track Controls (`v4/animation.py`)**: `linear`, `ease_in`, `ease_out`, `ease_in_out`, `smoothstep`, `cubic`, `cubic_bezier` (kèm `bezier: [x1,y1,x2,y2]`), `bounce`, `elastic`; hỗ trợ `delay`, `repeat`, `loop`, `ping_pong`, `target_ids` + `stagger`, `sequence` / `chain`.
- **Environment FX (`v8/environment_fx.py`)**: `rain`, `raindrops`, `snow`, `dust`, `fog`, `smoke`, `steam`, `clouds`, `stars`, `sparkle`, `lightning`, `wind`, `falling_leaves`, `bubbles`, `fireflies`, `water_ripple`, `water_splash`, `embers`, `confetti`, `speed_lines`, `shockwave`, `floating_particles`, `sunlight_rays`, `day_night_cycle`, `stress_scribble`, `inspiration_bulb`, `exhaustion_sweat`, `confusion_marks`.
- **Lighting & Shadows (`v8/lighting_shadow.py`)**: `ambient_light`, `point_light`, `spot_light`, `directional_light`, `area_light`, `rim_light`, `light_cone`, `god_rays`, `window_light`, `screen_light`, `neon_glow`, `flickering_light`, `pulsing_light`, `moving_light`, `day_night_lighting` | `contact_shadow`, `soft_shadow`, `drop_shadow`, `ambient_shadow`, `ground_shadow`, `long_shadow`, `dynamic_character_shadow`.
- **Color Presets (`v8/post_processing.py`)**: `cinematic_warm`, `cinematic_cool`, `documentary`, `warm_cozy`, `dark_moody`, `clean_explainer`, `retro`, `sunset`, `night`, `dramatic`, `pastel`, `noir`.
- **Motion Graphics (`v8/motion_graphics.py`)**: `pop_label`, `kinetic_typography`, `typewriter`, `word_reveal`, `character_reveal`, `text_bounce`, `text_slide`, `text_scale`, `text_rotation`, `text_highlight`, `underline_reveal`, `handwriting_reveal`, `stamp_effect`, `thought_bubble`, `speech_bubble`, `lower_third`, `chapter_title`, `location_card`, `time_card`, `animated_counter`, `animated_progress_bar`, `animated_checklist`, `animated_arrows`, `animated_highlight`, `animated_circle`, `animated_diagram`, `split_screen`, `comparison_card`, `before_after`, `timeline_graphic`, `gauge`, `animated_bar_chart`, `animated_line_chart`, `animated_pie_chart`, `animated_donut_chart`, `network_diagram`, `flow_diagram`, `icon_reveal`.
- **SFX (`v8/sfx_engine.py`)**: `whoosh`, `swoosh`, `pop`, `click`, `tick`, `tap`, `ding`, `thud`, `impact`, `boom`, `riser`, `sparkle`, `notification`, `keyboard`, `footsteps`, `door_open`, `door_close`, `paper`, `scribble`, `shutter`, `heartbeat`, `wind`, `rain`, `thunder`, `water`, `transition`.
