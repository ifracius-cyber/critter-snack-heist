# Auctioneer asset index ("Sell It LIVE!", place 89701865353002)

Every cloud asset the Auctioneer place uses, with its Asset Manager name and id. Generated 2026-12-20.
The live copy (with an example path for each asset) is the ModuleScript **`ReplicatedStorage.AssetIndex`** in the place:

```lua
local Index = require(game.ReplicatedStorage.AssetIndex)
Index.byId["104343069715219"].name   --> "veh_bike_default_body"
Index.byName["furn_gear_ring_light"].id
for _, a in Index.list do print(a.name, a.id, a.type, a.what, a.usedAt) end
```

## Naming scheme (Asset Manager / Creator Hub display names, group 2msg 6338302)

`category_item_variant[_lod1]`, snake_case. Gunnu's ModelIds (ELEC_001..010, CARD_001..010, STYLE_001..010) stay exactly as they are.

| Prefix | What | Where it lives in the place |
|---|---|---|
| `veh_<type>_<skin or shared>_<part>` | vehicles: bike, scooter, sedan, sport_bike, sports_car | `ServerStorage.AssetLibrary.Vehicles.<Type>.<Skin>.<Part>`; default bike also in `ReplicatedStorage.Intro.Props.Bike` |
| `furn_<cat>_<item>` | stream room furniture (decor, desk, gear, seat, store) | `ReplicatedStorage.Furniture` / `FurnitureLOD1` |
| `prod_<MODELID>_<part>` | stream products, named by Gunnu's ModelId | `ReplicatedStorage.Stream.Products.<MODELID>.Main/Part2/Part3` |
| `ship_*` | shipping and packing props | `ReplicatedStorage.Stream.Shipping` / `ShippingLOD1` |
| `home_*` | starter house props (`home_gdoor_*` = garage door) | `ServerStorage.AssetLibrary.HomeProps(LOD1)`, `GarageDoor(LOD1)` |
| `cut_alley_*`, `cut_rest_*` | intro cutscene alley and restaurant kitchen | `ReplicatedStorage.Intro`, `ServerStorage.AssetLibrary.CutsceneProps(LOD1)` |
| `env_mtn_*` | background mountains | `Workspace.Map.Mountains`, `ServerStorage.AssetLibrary.MountainKit` |
| `shop_*` | shop interior kit | `Workspace.Map` shops, `ServerStorage.AssetLibrary.ShopKit` |
| `grade_*` | card grading lab kit | `Workspace.Map` grading lab, `ServerStorage.AssetLibrary.GradingKit` |
| `tex_*` | images: `tex_<set>_palette` palette atlas, `tex_bld_*` facade decals, `tex_fx_*` VFX, `tex_ui_*` UI | |
| `src_*` | uploaded FBX source bundles; not placed in the map | |
| `_lod1` suffix | the low-detail far version of the same prop | |

Rules for agents:
- Only cloud display names changed. No Instance in the place was renamed and no id changed, so scripts and Gunnu's ModelIds work as before.
- Name every new upload with this scheme, then add it to `ReplicatedStorage.AssetIndex` and to this file.
- Third-party assets (sky, stud texture, intro sounds) and Mustafa's own user uploads can't be renamed with the group token; they are listed at the bottom.

## Source bundles (Model)

| Name | Id |
|---|---|
| src_cut_kitchen_alley / _lod1 | 119637132390901 / 74253920060136 |
| src_env_mountains_kit_v2 | 76507665826486 |
| src_env_mountains_kit_v1_old | 110756583890175 |
| src_furn_gear_tiers / _lod1 | 92507834505976 / 119269188280861 |
| plot_t2_props / _lod1 (Garage unit: glass door, LED panels, hex felt) | 129919793095435 / 90682514245630 |
| plot_t3_props_v2 / _lod1 (Studio Apartment: stair, loft window, door, lantern; `ServerStorage.AssetLibrary.PlotTier3(LOD1)`) | 128074805090698 / 70711784012899 |
| plot_t3_props / _lod1 (old 14-riser stair, unused) | 134359610800685 / 81502266207794 |
| tex_plot_t2_palette_v3 / tex_plot_t3_palette (Image) | 135801257909074 / 92923668271765 |
| ship_pack_station_levels / _lod1 (packing station L1-L4; `ReplicatedStorage.Stream.Shipping(LOD1).ship_pack_station_l1..l4`, raw in `ServerStorage.AssetLibrary.PackStation(LOD1)`) | 132635692528946 / 97345185979445 |
| tex_ship_pack_station_palette (Image) | 91349225778966 |
| src_furn_pack2_set7 / _lod1 | 140504866499668 / 127171471815829 |
| src_furn_pack2_bed / _lod1 | 123855626312203 / 99207829848561 |
| src_furn_pack1 / _lod1 | 93740935874735 / 128936324138433 |
| src_grade_lab_kit | 100601665110573 |
| src_home_gdoor / _lod1 | 75421024183907 / 94780418506482 |
| src_home_props / _lod1 | 84365593215360 / 95334902150868 |
| src_prod_CARD | 90366204828969 |
| src_prod_ELEC | 91276692177417 |
| src_prod_STYLE_v2 | 79215535338965 |
| src_ship_boxes / _lod1 | 92051274403499 / 124438419689796 |
| src_ship_props / _lod1 | 128493512279808 / 95685772021298 |
| src_shop_interior_kit | 129572052532927 |
| src_veh_bike | 115968578698293 |
| src_veh_scooter | 89449947920375 |
| src_veh_sedan | 101962623720879 |
| src_veh_sport_bike | 124150676819782 |
| src_veh_sports_car | 73584854509749 |

## Images (group)

| Name | Id | Notes |
|---|---|---|
| tex_bld_dock_shutter | 89504973660161 | facade decal |
| tex_bld_door_glass | 112023619111986 | facade decal |
| tex_bld_door_panels | 83977472962658 | facade decal |
| tex_bld_plinth_stone | 71597924399151 | facade decal |
| tex_bld_shop_display | 136590670931702 | facade decal |
| tex_bld_wall_brick | 78520558814427 | facade decal |
| tex_bld_wall_panels | 123294143584626 | facade decal |
| tex_bld_wall_siding | 107688162765365 | facade decal |
| tex_bld_window_home_butter | 95270709249831 | facade decal |
| tex_bld_window_home_mint | 135005548640405 | facade decal |
| tex_bld_window_home_pink | 88514876757929 | facade decal |
| tex_bld_window_office | 73280740251611 | facade decal (392 uses) |
| tex_cut_kitchen_alley_palette | 81627892023500 | palette |
| tex_env_mountains_palette | 92893792369749 | palette |
| tex_furn_gear_tiers_palette | 138982535730634 | palette |
| tex_furn_pack2_palette | 133716564975293 | palette |
| tex_furn_pack2_bed_palette | 132907140243909 | palette |
| tex_furn_pack1_palette | 126501590765529 | palette |
| tex_fx_snow_crystals | 99645401706386 | intro snow particles |
| tex_fx_snow_soft | 91747258467163 | intro snow particles |
| tex_grade_lab_palette | 93828530121792 | palette |
| tex_home_gdoor_palette | 74447838739163 | palette |
| tex_home_props_palette | 83498503774139 | palette |
| tex_prod_CARD_palette | 110275068869994 | palette |
| tex_prod_ELEC_palette | 83588097702738 | palette |
| tex_prod_STYLE_palette | 84452862554069 | palette |
| tex_ship_boxes_palette | 96852173634036 | palette |
| tex_ship_props_palette | 132773549197342 | palette (sRGB; old linear 98846289555639 renamed tex_ship_props_palette_linear_unused) |
| tex_shop_interior_palette | 133594943937905 | palette |
| tex_veh_bike_palette | 135928418168543 | palette |
| tex_veh_scooter_palette | 72390155897938 | palette |
| tex_veh_sedan_palette | 136399795157598 | palette |
| tex_veh_sport_bike_palette | 125462900402209 | palette |
| tex_veh_sports_car_palette | 107133871558373 | palette |

## Meshes: environment, shop, grading lab

| Name | Id |
|---|---|
| env_mtn_foothill | 107776514228892 |
| env_mtn_green_hill | 90181135251781 |
| env_mtn_range | 115296967375535 |
| env_mtn_rock_ridge | 130639798406167 |
| env_mtn_snow_peak | 140247217129810 |
| env_mtn_snow_twin | 140649321223264 |
| env_mtn_tunnel_hill | 129492901158089 |
| shop_checkout_counter | 109390290640475 |
| shop_clothes_rack | 91654563161684 |
| shop_collectible_cabinet | 87256970056977 |
| shop_collectible_cabinet_glass | 80909714952351 |
| shop_glass_case | 98363771935661 |
| shop_glass_case_glass | 78519882608340 |
| shop_gondola | 112985241761508 |
| shop_pack_stand | 83325101346276 |
| shop_plant | 127184915475248 |
| shop_wall_shelf | 124642878678583 |
| grade_grading_desk | 131496525254511 |
| grade_intake_counter | 90933860990248 |
| grade_reveal_pedestal | 84645261717612 |
| grade_slab_sealer | 108515172874727 |
| grade_slab_wall | 113705158879386 |
| grade_slab_wall_glass | 137742457465871 |
| grade_vault_door | 136449865490620 |

## Meshes: intro cutscene sets (main / LOD1)

| Name | Id | LOD1 id |
|---|---|---|
| cut_alley_dumpster | 114878891782096 | 89413325234981 |
| cut_alley_trash_bags | 121278534676317 | 121168897298232 |
| cut_alley_wall_lamp | 81113971406626 | 125709586638836 |
| cut_rest_back_door | 132111353646730 | 132851922552391 |
| cut_rest_pendant_lamp | 122772543102918 | 75641426405382 |
| cut_rest_pizza_oven | 79101719340642 | 85482474721480 |
| cut_rest_prep_counter | 137732046410880 | 75780818838145 |
| cut_rest_wall_shelf | 82583970251777 | 83898462202132 |

## Meshes: starter house (main / LOD1)

| Name | Id | LOD1 id |
|---|---|---|
| home_armchair | 135087788729498 | 138732212486085 |
| home_backpack | 136748021851479 | 107720871390730 |
| home_bed_single | 87618532044732 | 120421480964465 |
| home_bookshelf | 114508141212728 | 86240118856716 |
| home_coffee_table | 128412941260464 | 70724881161234 |
| home_dresser | 115009117109677 | 122976654646199 |
| home_floor_lamp | 92082692644956 | 131577361979733 |
| home_gdoor_panel_1 | 95170133301469 | 70855552695802 |
| home_gdoor_panel_2 | 87206376383690 | 131140608969843 |
| home_gdoor_panel_3 | 109942292212077 | 98906717810560 |
| home_gdoor_panel_4 | 96327267772750 | 119727943507808 |
| home_gdoor_track | 137108256705139 | 81884726643924 |
| home_nightstand | 71373458262691 | 89162233432699 |
| home_phone | 132080982317779 | 90294687495637 |
| home_red_cap | 113073390341957 | 113273926959311 |
| home_rug | 135495945835885 | 73079569707161 |
| home_side_table | 81500900730995 | 86333857472620 |
| home_sofa | 130277172297100 | 85309607291749 |
| home_table_lamp | 79098688951341 | 117751941769853 |
| home_tv_stand | 87687415886511 | 87980991392558 |

## Meshes: stream room furniture (main / LOD1)

| Name | Id | LOD1 id |
|---|---|---|
| furn_decor_ceiling_light | 131733274016781 | 81343905348602 |
| furn_decor_cork_board | 94502640665054 | 71705687858491 |
| furn_decor_desk_lamp | 137433350027842 | 92419222987737 |
| furn_decor_live_neon | 111228964763346 | 127009944626640 |
| furn_decor_potted_plant | 87123047650051 | 117782750561679 |
| furn_decor_small_rug | 105131358643749 | 71487793956325 |
| furn_decor_sold_poster | 119911974199606 | 114257700992715 |
| furn_desk_folding_table | 99329549882203 | 96417873473707 |
| furn_desk_streaming_desk | 87924171287081 | 94234956044156 |
| furn_gear_boom_mic | 128846195075165 | 72594307006092 |
| furn_gear_dslr_tripod | 80997818182066 | 127742125360619 |
| furn_gear_dual_monitor | 138433818258054 | 102197002112866 |
| furn_gear_headset | 139387175682445 | 92334089865819 |
| furn_gear_phone_tripod | 132018914593736 | 123614812123863 |
| furn_gear_rgb_tubes | 100424981206832 | 123759476306217 |
| furn_gear_ring_light | 121880840692091 | 135765839193919 |
| furn_gear_single_monitor | 125003913605098 | 136371419994729 |
| furn_gear_softbox | 118813543626227 | 127753502847096 |
| furn_gear_triple_monitor | 89059473901974 | 85462055411259 |
| furn_gear_usb_mic | 122369657467772 | 133864001465312 |
| furn_gear_webcam | 122317245237052 | 102163009881127 |
| furn_seat_gaming_chair | 127991773462531 | 77555562860496 |
| furn_seat_plastic_chair | 87592213792374 | 118306864637042 |
| furn_store_box_stack | 139594015933847 | 73858467339294 |
| furn_store_slab_wall | 135009281935742 | 79420841191904 |
| furn_store_wire_shelf | 120979554705374 | 105588116850576 |

## Meshes: shipping props (main / LOD1)

| Name | Id | LOD1 id |
|---|---|---|
| ship_bubble_roll | 124473474664906 | 125941040647592 |
| ship_bubble_wrap | 81970192044086 | 104058938694098 |
| ship_dropoff_bin | 73790771150490 | 124957882759724 |
| ship_label | 126406132302995 | 118492836041849 |
| ship_label_printer | 109009618077007 | 71560410172027 |
| ship_paper_fill | 71962114524473 | 115564630807301 |
| ship_paper_wad | 88408126885413 | 119161665668165 |
| ship_peanut_fill | 98024875135643 | 83564094489320 |
| ship_peanuts_carton | 115505629737534 | 85665212506164 |
| ship_tape_gun | 82562830927286 | 73591114586162 |
| ship_tape_roll | 72698825993287 | 128823102821946 |
| ship_tape_seal | 109910676145397 | 79325311883981 |
| ship_box_small_closed | 83827514869681 | 85408522307777 |
| ship_box_small_open | 73943265760727 | 72880656562980 |
| ship_box_medium_closed | 105933045141938 | 124933065410466 |
| ship_box_medium_open | 93557165858167 | 133383960712118 |

## Meshes: stream products (Gunnu's ModelIds)

Each lives at `ReplicatedStorage.Stream.Products.<MODELID>`. Mesh names are `prod_<ModelId>_main`, `_part2`, `_part3`.

| ModelId | main | part2 | part3 |
|---|---|---|---|
| CARD_001 | 136234419170703 | | |
| CARD_002 | 118895129824809 | | |
| CARD_003 | 81276751401530 | | |
| CARD_004 | 94772338026057 | | |
| CARD_005 | 134661839353711 | | |
| CARD_006 | 109803688652851 | | |
| CARD_007 | 116043708750415 | | |
| CARD_008 | 79109890067065 | | |
| CARD_009 | 128718602764406 | | |
| CARD_010 | 134888654972941 | | |
| ELEC_001 | 119592931207588 | | |
| ELEC_002 | 78296867908623 | | |
| ELEC_003 | 132144657042979 | | |
| ELEC_004 | 80546079472712 | | |
| ELEC_005 | 80023165143256 | | |
| ELEC_006 | 121620334979252 | | |
| ELEC_007 | 98316905233500 | | |
| ELEC_008 | 119852307190017 | | |
| ELEC_009 | 70860572406098 | | |
| ELEC_010 | 112247005422536 | | |
| STYLE_001 | 70970359757255 | 110948691844217 | |
| STYLE_002 | 81568388635944 | 96079665379012 | 86054097763522 |
| STYLE_003 | 93884841592746 | 81199544312653 | |
| STYLE_004 | 93649637185136 | 111894197253620 | |
| STYLE_005 | 116292961864538 | 131310854299729 | 108065005822698 |
| STYLE_006 | 133929089722712 | 72548247693840 | 103023894738354 |
| STYLE_007 | 101053206393120 | 88629904936874 | 73005625559965 |
| STYLE_008 | 76704424637630 | 102930231499407 | 119156007363950 |
| STYLE_009 | 126601015808667 | 85127498213353 | 135255854871639 |
| STYLE_010 | 128533125706688 | 127898068045315 | 87323948620266 |

## Meshes: vehicles

Names are `veh_<type>_<skin>_<part>`; parts named `shared` are used by every skin of that vehicle.

**Bike**

| Skin | body | crank | handlebar | wheel_back | wheel_front |
|---|---|---|---|---|---|
| default | 104343069715219 | 137613509495772 | 126724908723429 | 70966322088418 | 71853133847843 |
| bubblegum | 102313044725655 | 73954062120362 | 93262018471857 | 114683476581485 | 114653429344543 |
| flame | 82527852140758 | 118269145750495 | 136739297995016 | 82385821855630 | 111126315713060 |
| gold | 102492060216588 | 83542052507874 | 75367391475342 | 110617398385178 | 134886952952899 |
| mint | 134026642976209 | 119463687428662 | 83475672103164 | 123010280784239 | 95265186563949 |

**Scooter**

| Skin | body | handlebar | wheel_back | wheel_front |
|---|---|---|---|---|
| default | 70992465470686 | 82993755773665 | 121243903936640 | 140409938092630 |
| bumble_buzz | 105909615488274 | 73378976528383 | 96589297021108 | 90088314634089 |
| holo_foil | 97971208109205 | 82772199031450 | 82279959481826 | 70825396363441 |
| midnight_racer | 105729642948767 | 130266133591381 | 120616145364477 (`_wheel`, both) | same |
| mint_sorbet | 121394627759459 | 74456450348464 | 80864471981776 | 96103450146697 |

**Sedan**

| Name | Id |
|---|---|
| veh_sedan_shared_blackout | 103499384295400 |
| veh_sedan_shared_glass | 136305245805954 |
| veh_sedan_shared_interior | 95374347814899 |
| veh_sedan_shared_lights | 132251860564540 |
| veh_sedan_shared_plates | 87642416426648 |
| veh_sedan_shared_steering_wheel | 129544073827236 |
| veh_sedan_shared_trim | 125789607516698 |
| veh_sedan_default_body / roof / trim | 74506933165975 / 85323871977976 / 127878796452491 |
| veh_sedan_default_wheel_fl / fr / rl / rr | 126259482112875 / 114849208286672 / 120997515259669 / 108950399013573 |
| veh_sedan_card_courier_body / courier_kit / lights / roof / trim | 86445072963514 / 87169471214782 / 103831792493513 / 95317807264354 / 96324792757119 |
| veh_sedan_card_courier_wheel_fl / fr / rl / rr | 96285473539913 / 72256037434873 / 91669307748678 / 96127058727348 |
| veh_sedan_cherry_racer_body / body_kit / lights / race_kit / roof | 139402817036951 / 122396909330304 / 133296253077424 / 135814334699516 / 110889938017836 |
| veh_sedan_cherry_racer_wheel_fl / fr / rl / rr | 103668137638176 / 132219519563117 / 124879190155031 / 113985361390023 |
| veh_sedan_golden_gavel_body / body_kit / blackout / gavel_kit / roof / trim | 90841232919073 / 76451780715370 / 73249923364130 / 88756917768127 / 86442213635797 / 72134214084958 |
| veh_sedan_golden_gavel_wheel_fl / fr / rl / rr | 105641205976975 / 124526956103026 / 139743141032332 / 95076294186115 |
| veh_sedan_lemon_drop_body / lights / retro_kit / roof / trim | 107909996285416 / 91311637234465 / 139295590267663 / 81247606705208 / 92333473655542 |
| veh_sedan_lemon_drop_wheel_fl / fr / rl / rr | 140582409848585 / 89328044981721 / 79984781192446 / 90970836020666 |
| veh_sedan_prism_star_body / body_kit / lights / roof / star_kit | 91775250492814 / 84119666622760 / 99569362727213 / 131730198845371 / 103364961536601 |
| veh_sedan_prism_star_wheel_fl / fr / rl / rr | 97378551576313 / 114848658092077 / 121578308278714 / 99446876528119 |

**Sport bike** (`veh_sport_bike_shared_handlebar` = 104812257746497)

| Skin | body | fork | glass | lights | wheel_back | wheel_front | handlebar |
|---|---|---|---|---|---|---|---|
| blaze_streak | 118954685686216 | 107519884583252 | 137970974278341 | 105483783459456 | 74530920980092 | 110355679256168 | shared |
| lime_zest | 111492554732722 | 124289586283455 | 110551730406226 | 111950314932769 | 100279523130907 | 125213002636383 | 140547948727766 |
| prism_nova | 73479851836109 | 81453368742081 | 96411713008438 | 126785633677527 | 87084223080642 | 104219881879583 | shared |
| shadow_carbon | 100706455150390 | 84986099602955 | 99866225737315 | 119268612442005 | 130302383071938 | 108466621632439 | 106807767753622 |
| volt_racer | 90723105837383 | 77680875550186 | 107465867604556 | 83750999986704 | 77468174982753 | 112374900338411 | shared |

**Sports car**

| Skin | body | glass | lights | steering_wheel | wheel_fl | wheel_fr | wheel_rl | wheel_rr |
|---|---|---|---|---|---|---|---|---|
| cherry_rocket | 98956280120189 | 109657130202745 | 111685916291635 | 98302451242863 | 105184848564667 | 115812657558103 | 70584746923244 | 89604027468005 |
| midnight_carbon | 123364652286014 | 137033638622427 | 84753673899168 | 96788948316703 | 72995090877986 | 114924780080089 | 110503231823134 | 73971154466810 |
| mint_breeze | 103419211742344 | 76472934742267 | 78306870046932 | 123118135634838 | 71558711008852 | 98886344223980 | 137928172921713 | 121564716983655 |
| prism_nova | 106076202885166 | 76867831037720 | 72353950694453 | 129230045914263 | 126424147619623 | 115810688342172 | 101664596817557 | 108961752313363 |
| solar_flames | 81454058802575 | 80240879388248 | 94318068787620 | 126176736870384 | 121652617276989 | 88351612239160 | 122254692075554 | 96519827432609 |

## Not renameable with the group token

**Mustafa's own user uploads, used only from scripts.** They are still named `Assistant_<hash>.png`. These are the suggested names if you rename them by hand in Creator Hub:

| Id | Suggested name | Used by |
|---|---|---|
| 96699634824236 | tex_fx_flame_glow | ReplicatedStorage.Auctioneer.Vehicles.FlameFX |
| 129336130185194 | tex_fx_flame_puff | FlameFX |
| 95316476352764 | tex_fx_flame_tongue | FlameFX |
| 104694717068907 | tex_fx_flame_smoke | FlameFX |
| 105053336736282 | tex_fx_flame_spark | FlameFX |
| 98605440533787 | tex_fx_flame_star | FlameFX |
| 140295597631949 | tex_fx_flame_thrust | FlameFX |
| 93573943800443 | tex_fx_flame_shock | FlameFX |
| 73285918783818 | tex_fx_exhaust_flipbook_cherry | FlameFX |
| 110249190439226 | tex_fx_exhaust_flipbook_mint | FlameFX |
| 76350825136485 | tex_fx_exhaust_flipbook_midnight | FlameFX |
| 80836844676747 | tex_fx_exhaust_flipbook_solar | FlameFX |
| 122685045980396 | tex_fx_exhaust_flipbook_prism | FlameFX |
| 83620618689796 | tex_fx_exhaust_flipbook_volt | FlameFX |
| 108766476090432 | tex_fx_exhaust_flipbook_lime | FlameFX |
| 88028094634612 | tex_fx_exhaust_flipbook_shadow | FlameFX |
| 112179533971455 | tex_fx_exhaust_flipbook_blaze | FlameFX |
| 79477224656878 | tex_ui_tunnel_fade_city | StarterPlayer.StarterPlayerScripts.TunnelFadeClient |
| 82509269555956 | tex_ui_tunnel_fade_lane | TunnelFadeClient |

**Third-party assets** (other creators; listed here for reference only):

| Id | Name on Roblox | Used at |
|---|---|---|
| 123115403264168 | Phone Notification (group 806018114) | ReplicatedStorage.Intro.Sounds.SIL_PhoneBuzz |
| 9044748803 | Dignity (APMOfficial) | Intro.Sounds.SIL_Music_Intro |
| 9112764040 | Crickets Canyon 1 | Intro.Sounds.SIL_Amb_Evening |
| 9113260537 | Bag Zipper | Intro.Sounds.SIL_Zipper |
| 9113429966 | Bicycle Pedal 1 | Intro.Sounds.SIL_Bike |
| 9116395089 | Magic Glows chiming hits | Intro.Sounds.SIL_Idea |
| 9118152877 | Restaurant bistro ambience | Intro.Sounds.SIL_Amb_Kitchen |
| 9119218924 | Slot Machine 1 | Intro.Sounds.SIL_CashShower |
| 9120371080 | Vehicle door slam | Intro.Sounds.SIL_DoorSlam |
| 78365732356269 | creaking-door-2 | Intro.Sounds.SIL_DoorOpen |
| 13107325341, 13107329809, 13107334845, 13107337703, 13107340396, 13107344387 | skybox faces | Lighting.Sky |
| 6196665106, 6412503613, 6444320592, 6444884337, 6444884785 | old sky, sun, moon | ServerStorage.LightingBackup_v79.Sky |
| 6372755229 | Grid | Workspace.Baseplate.Texture |
| 7447638591 | studTexture | about 64,800 Studs textures on map trees and props |

## Palette sRGB fix (2026-12-20)
Every Auctioneer Blender exporter used to write palette atlases with linear colour values, so props looked darker and more saturated in Roblox than in the Blender renders. All palettes were re-uploaded as sRGB copies, and every MeshPart TextureID in the place was swapped. The old ids were renamed `<name>_linear_unused` on Roblox. The ids in the tables above are the new sRGB ones. The exporters now write sRGB by default (`export_propset_roblox.py --linear` reproduces the old output).
