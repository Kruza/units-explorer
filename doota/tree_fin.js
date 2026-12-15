// Generated from game files - do not edit by hand
window.researchTree = {
 "nation": "Finland",
 "source": "Call to Arms - Gates of Hell: gamelogic.pak / set/dynamic_campaign/unit_research_fin.set (+ localizations/default.pak); rows 0-25 (infantry & support section)",
 "extracted": "2026-12-15",
 "nodes": [
  {
   "id": "single_officer",
   "requires": [],
   "cost": 0,
   "x": 0,
   "y": 2,
   "kind": "squad",
   "start": true
  },
  {
   "id": "defense_level_1",
   "requires": [
    "reinforcement_stage_2"
   ],
   "cost": 1,
   "x": 2,
   "y": 0,
   "kind": "defense",
   "name": "Small Defenses"
  },
  {
   "id": "defense_level_2",
   "requires": [
    "reinforcement_stage_3",
    "defense_level_1"
   ],
   "cost": 5,
   "x": 4,
   "y": 0,
   "kind": "defense",
   "name": "Medium Defenses"
  },
  {
   "id": "defense_level_3",
   "requires": [
    "reinforcement_stage_4",
    "defense_level_2"
   ],
   "cost": 7,
   "x": 6,
   "y": 0,
   "kind": "defense",
   "name": "Large Defenses"
  },
  {
   "id": "reinforcement_stage_2",
   "requires": [
    "single_officer"
   ],
   "cost": 0,
   "x": 1,
   "y": 1,
   "kind": "stage",
   "name": "Call-in Stage 2"
  },
  {
   "id": "reinforcement_stage_3",
   "requires": [
    "reinforcement_stage_2",
    "team_officer_con"
   ],
   "cost": 1,
   "x": 3,
   "y": 1,
   "kind": "stage",
   "name": "Call-in Stage 3"
  },
  {
   "id": "reinforcement_stage_4",
   "requires": [
    "reinforcement_stage_3",
    "squad_officer_con"
   ],
   "cost": 1,
   "x": 5,
   "y": 1,
   "kind": "stage",
   "name": "Call-in Stage 4"
  },
  {
   "id": "reinforcement_stage_5",
   "requires": [
    "reinforcement_stage_4",
    "120mm_krh40_mortar_barrage"
   ],
   "cost": 1,
   "x": 7,
   "y": 1,
   "kind": "stage",
   "name": "Call-in Stage 5"
  },
  {
   "id": "conquest_blenheim_recon",
   "requires": [
    "single_officer"
   ],
   "cost": 1,
   "x": 0,
   "y": 4,
   "kind": "offmap",
   "name": "Blenheim Recon"
  },
  {
   "id": "conquest_blenheim_light",
   "requires": [
    "team_officer_con"
   ],
   "cost": 1,
   "x": 2,
   "y": 4,
   "kind": "offmap",
   "name": "Blenheim 50kg Bomb"
  },
  {
   "id": "conquest_blenheim",
   "requires": [
    "squad_officer_con"
   ],
   "cost": 1,
   "x": 4,
   "y": 4,
   "kind": "offmap",
   "name": "Blenheim 250kg Bomb"
  },
  {
   "id": "122mm_m1910_fin_smoke_barrage",
   "requires": [
    "single_officer"
   ],
   "cost": 1,
   "x": 0,
   "y": 3,
   "kind": "offmap",
   "name": "Medium Smoke Barrage"
  },
  {
   "id": "81mm_krh36_mortar_barrage",
   "requires": [
    "team_officer_con"
   ],
   "cost": 1,
   "x": 2,
   "y": 3,
   "kind": "offmap",
   "name": "Medium Mortar Barrage"
  },
  {
   "id": "122mm_m1910_fin_artillery_barrage",
   "requires": [
    "squad_officer_con"
   ],
   "cost": 1,
   "x": 4,
   "y": 3,
   "kind": "offmap",
   "name": "Medium Artillery Barrage"
  },
  {
   "id": "120mm_krh40_mortar_barrage",
   "requires": [
    "squad_officer_con"
   ],
   "cost": 8,
   "x": 6,
   "y": 2,
   "kind": "offmap",
   "name": "Heavy Mortar Barrage"
  },
  {
   "id": "155mm_h17_artillery_barrage",
   "requires": [
    "120mm_krh40_mortar_barrage"
   ],
   "cost": 1,
   "x": 7,
   "y": 3,
   "kind": "offmap",
   "name": "Heavy Artillery Barrage"
  },
  {
   "id": "team_officer_con",
   "requires": [
    "single_officer"
   ],
   "cost": 2,
   "x": 2,
   "y": 2,
   "kind": "squad"
  },
  {
   "id": "squad_officer_con",
   "requires": [
    "team_officer_con"
   ],
   "cost": 5,
   "x": 4,
   "y": 2,
   "kind": "squad"
  },
  {
   "id": "single_engineer",
   "requires": [],
   "cost": 2,
   "x": 0,
   "y": 11,
   "kind": "squad"
  },
  {
   "id": "single_ap_miner",
   "requires": [
    "single_engineer"
   ],
   "cost": 0,
   "x": 1,
   "y": 10,
   "kind": "squad"
  },
  {
   "id": "single_at_miner",
   "requires": [
    "single_ap_miner"
   ],
   "cost": 0,
   "x": 2,
   "y": 10,
   "kind": "squad"
  },
  {
   "id": "single_flamer",
   "requires": [
    "single_engineer"
   ],
   "cost": 0,
   "x": 1,
   "y": 11,
   "kind": "squad"
  },
  {
   "id": "squad_heavy_engineer_mid_con",
   "requires": [
    "single_flamer"
   ],
   "cost": 2,
   "x": 2,
   "y": 12,
   "kind": "squad"
  },
  {
   "id": "squad_engineer_mid_con",
   "requires": [
    "single_at_miner",
    "single_flamer"
   ],
   "cost": 2,
   "x": 3,
   "y": 11,
   "kind": "squad"
  },
  {
   "id": "squad_eng_flame_con",
   "requires": [
    "squad_engineer_mid_con"
   ],
   "cost": 0,
   "x": 4,
   "y": 10,
   "kind": "squad"
  },
  {
   "id": "single_at",
   "requires": [],
   "cost": 0,
   "x": 0,
   "y": 6,
   "kind": "squad"
  },
  {
   "id": "20mm_l39",
   "requires": [
    "single_at"
   ],
   "cost": 1,
   "x": 2,
   "y": 6,
   "kind": "vehicle",
   "name": "20 Pst Kiv/39"
  },
  {
   "id": "single_at_pzs_late_con",
   "requires": [
    "20mm_l39",
    "reinforcement_stage_4"
   ],
   "cost": 5,
   "x": 5,
   "y": 6,
   "kind": "squad"
  },
  {
   "id": "squad_at_late_con",
   "requires": [
    "single_at_pzs_late_con"
   ],
   "cost": 3,
   "x": 7,
   "y": 6,
   "kind": "squad"
  },
  {
   "id": "squad_rifle_early_con",
   "requires": [
    "squad_fortress_rifle_early_con"
   ],
   "cost": 2,
   "x": 1,
   "y": 20,
   "kind": "squad"
  },
  {
   "id": "squad_rifle_lmg_early_con",
   "requires": [
    "squad_rifle_early_con"
   ],
   "cost": 1,
   "x": 2,
   "y": 20,
   "kind": "squad"
  },
  {
   "id": "squad_rifle_mid_con",
   "requires": [
    "squad_rifle_lmg_early_con"
   ],
   "cost": 2,
   "x": 5,
   "y": 20,
   "kind": "squad"
  },
  {
   "id": "squad_penal_mid_con",
   "requires": [
    "squad_rifle_mid_con"
   ],
   "cost": 1,
   "x": 5,
   "y": 19,
   "kind": "squad"
  },
  {
   "id": "squad_rifle_late_dp_con",
   "requires": [
    "squad_rifle_mid_con"
   ],
   "cost": 4,
   "x": 8,
   "y": 20,
   "kind": "squad"
  },
  {
   "id": "squad_rifle_late_dt_con",
   "requires": [
    "squad_rifle_late_dp_con"
   ],
   "cost": 1,
   "x": 9,
   "y": 20,
   "kind": "squad"
  },
  {
   "id": "squad_antitank_late_con",
   "requires": [
    "squad_rifle_late_dt_con"
   ],
   "cost": 1,
   "x": 10,
   "y": 20,
   "kind": "squad"
  },
  {
   "id": "squad_vet_rifle_mid_con",
   "requires": [
    "squad_rifle_mid_con"
   ],
   "cost": 2,
   "x": 6,
   "y": 19,
   "kind": "squad"
  },
  {
   "id": "squad_vet_rifle_late_con",
   "requires": [
    "squad_vet_rifle_mid_con",
    "squad_rifle_late_dp_con"
   ],
   "cost": 2,
   "x": 9,
   "y": 19,
   "kind": "squad"
  },
  {
   "id": "squad_elite_rifle_mid_con",
   "requires": [
    "squad_vet_rifle_mid_con"
   ],
   "cost": 2,
   "x": 7,
   "y": 18,
   "kind": "squad"
  },
  {
   "id": "squad_elite_rifle_late_con",
   "requires": [
    "squad_elite_rifle_mid_con",
    "squad_vet_rifle_late_con"
   ],
   "cost": 2,
   "x": 10,
   "y": 18,
   "kind": "squad"
  },
  {
   "id": "squad_marksmen_mid_con",
   "requires": [
    "squad_vet_rifle_mid_con"
   ],
   "cost": 1,
   "x": 6,
   "y": 18,
   "kind": "squad"
  },
  {
   "id": "squad_assault_mid_con",
   "requires": [
    "squad_rifle_mid_con"
   ],
   "cost": 2,
   "x": 6,
   "y": 20,
   "kind": "squad"
  },
  {
   "id": "squad_cav_mid_con",
   "requires": [
    "squad_rifle_mid_con"
   ],
   "cost": 3,
   "x": 5,
   "y": 22,
   "kind": "squad"
  },
  {
   "id": "squad_cav_late_con",
   "requires": [
    "squad_cav_mid_con",
    "squad_rifle_late_dp_con"
   ],
   "cost": 2,
   "x": 8,
   "y": 22,
   "kind": "squad"
  },
  {
   "id": "squad_vet_cav_mid_con",
   "requires": [
    "squad_cav_mid_con"
   ],
   "cost": 3,
   "x": 5,
   "y": 24,
   "kind": "squad"
  },
  {
   "id": "squad_vet_cav_late_con",
   "requires": [
    "squad_cav_late_con",
    "squad_vet_cav_mid_con"
   ],
   "cost": 2,
   "x": 8,
   "y": 24,
   "kind": "squad"
  },
  {
   "id": "squad_hrr_cav_mid_con",
   "requires": [
    "squad_cav_mid_con"
   ],
   "cost": 2,
   "x": 6,
   "y": 23,
   "kind": "squad"
  },
  {
   "id": "squad_hrr_cav_late_con",
   "requires": [
    "squad_hrr_cav_mid_con",
    "squad_cav_late_con"
   ],
   "cost": 2,
   "x": 9,
   "y": 23,
   "kind": "squad"
  },
  {
   "id": "squad_urr_cav_mid_con",
   "requires": [
    "squad_vet_cav_mid_con"
   ],
   "cost": 2,
   "x": 6,
   "y": 25,
   "kind": "squad"
  },
  {
   "id": "squad_urr_cav_late_con",
   "requires": [
    "squad_urr_cav_mid_con",
    "squad_vet_cav_late_con"
   ],
   "cost": 2,
   "x": 9,
   "y": 25,
   "kind": "squad"
  },
  {
   "id": "squad_jag_mid_con",
   "requires": [
    "squad_elite_rifle_mid_con"
   ],
   "cost": 3,
   "x": 8,
   "y": 17,
   "kind": "squad"
  },
  {
   "id": "squad_jag_late_con",
   "requires": [
    "squad_jag_mid_con",
    "squad_elite_rifle_late_con"
   ],
   "cost": 2,
   "x": 11,
   "y": 17,
   "kind": "squad"
  },
  {
   "id": "squad_jag_at_late_con",
   "requires": [
    "squad_jag_late_con"
   ],
   "cost": 1,
   "x": 12,
   "y": 17,
   "kind": "squad"
  },
  {
   "id": "squad_arm_jag_late_mot_con",
   "requires": [
    "squad_jag_late_con"
   ],
   "cost": 1,
   "x": 12,
   "y": 18,
   "kind": "squad"
  },
  {
   "id": "squad_arm_pio_late_mot_con",
   "requires": [
    "squad_arm_jag_late_mot_con"
   ],
   "cost": 0,
   "x": 12,
   "y": 19,
   "kind": "squad"
  },
  {
   "id": "squad_vet_jag_mid_con",
   "requires": [
    "squad_jag_mid_con"
   ],
   "cost": 3,
   "x": 9,
   "y": 16,
   "kind": "squad"
  },
  {
   "id": "squad_vet_jag_late_con",
   "requires": [
    "squad_vet_jag_mid_con",
    "squad_jag_late_con"
   ],
   "cost": 2,
   "x": 12,
   "y": 16,
   "kind": "squad"
  },
  {
   "id": "squad_jag_strike_mid_con",
   "requires": [
    "squad_vet_jag_mid_con"
   ],
   "cost": 1,
   "x": 10,
   "y": 15,
   "kind": "squad"
  },
  {
   "id": "squad_jag_strike_late_con",
   "requires": [
    "squad_jag_strike_mid_con",
    "squad_vet_jag_late_con"
   ],
   "cost": 1,
   "x": 13,
   "y": 15,
   "kind": "squad"
  },
  {
   "id": "squad_military_police_early_con",
   "requires": [],
   "cost": 0,
   "x": 0,
   "y": 18,
   "kind": "squad"
  },
  {
   "id": "squad_reserves_mid_con",
   "requires": [],
   "cost": 0,
   "x": 0,
   "y": 19,
   "kind": "squad"
  },
  {
   "id": "squad_fortress_rifle_early_con",
   "requires": [],
   "cost": 1,
   "x": 0,
   "y": 20,
   "kind": "squad"
  },
  {
   "id": "squad_civil_guard_early_con",
   "requires": [],
   "cost": 1,
   "x": 0,
   "y": 21,
   "kind": "squad"
  },
  {
   "id": "squad_border_guard_early_con",
   "requires": [
    "squad_rifle_lmg_early_con",
    "squad_civil_guard_early_con"
   ],
   "cost": 4,
   "x": 3,
   "y": 21,
   "kind": "squad"
  },
  {
   "id": "squad_border_jag_mid_con",
   "requires": [
    "squad_border_guard_early_con"
   ],
   "cost": 4,
   "x": 6,
   "y": 21,
   "kind": "squad"
  },
  {
   "id": "squad_border_jag_late_con",
   "requires": [
    "squad_border_jag_mid_con",
    "squad_rifle_late_dp_con"
   ],
   "cost": 4,
   "x": 9,
   "y": 21,
   "kind": "squad"
  },
  {
   "id": "squad_border_jag_at_late_con",
   "requires": [
    "squad_border_jag_late_con"
   ],
   "cost": 1,
   "x": 10,
   "y": 21,
   "kind": "squad"
  },
  {
   "id": "squad_scout_mid_con",
   "requires": [
    "squad_rifle_early_con"
   ],
   "cost": 1,
   "x": 1,
   "y": 17,
   "kind": "squad"
  },
  {
   "id": "squad_vet_scout_mid_con",
   "requires": [
    "squad_scout_mid_con"
   ],
   "cost": 1,
   "x": 1,
   "y": 15,
   "kind": "squad"
  },
  {
   "id": "squad_light_scout_mid_con",
   "requires": [
    "squad_vet_scout_mid_con"
   ],
   "cost": 2,
   "x": 2,
   "y": 15,
   "kind": "squad"
  },
  {
   "id": "squad_jag_scout_late_con",
   "requires": [
    "squad_vet_scout_mid_con"
   ],
   "cost": 3,
   "x": 1,
   "y": 14,
   "kind": "squad"
  },
  {
   "id": "single_sniper",
   "requires": [
    "squad_scout_mid_con"
   ],
   "cost": 1,
   "x": 0,
   "y": 16,
   "kind": "squad"
  },
  {
   "id": "white_death_con",
   "requires": [
    "single_sniper",
    "squad_vet_scout_mid_con"
   ],
   "cost": 4,
   "x": 0,
   "y": 14,
   "kind": "squad"
  },
  {
   "id": "squad_sissi_mid_con",
   "requires": [
    "squad_vet_scout_mid_con"
   ],
   "cost": 4,
   "x": 2,
   "y": 14,
   "kind": "squad"
  },
  {
   "id": "squad_hq_lr_mid_con",
   "requires": [
    "squad_light_scout_mid_con"
   ],
   "cost": 2,
   "x": 4,
   "y": 15,
   "kind": "squad"
  },
  {
   "id": "squad_hq_lr_pio_mid_con",
   "requires": [
    "squad_hq_lr_mid_con"
   ],
   "cost": 0,
   "x": 4,
   "y": 14,
   "kind": "squad"
  },
  {
   "id": "squad_hq_lr_recon_mid_con",
   "requires": [
    "squad_hq_lr_mid_con"
   ],
   "cost": 1,
   "x": 4,
   "y": 16,
   "kind": "squad"
  },
  {
   "id": "squad_hq_lr_jag_mid_con",
   "requires": [
    "squad_hq_lr_mid_con"
   ],
   "cost": 2,
   "x": 5,
   "y": 14,
   "kind": "squad"
  },
  {
   "id": "squad_hq_lr_late_con",
   "requires": [
    "squad_hq_lr_mid_con"
   ],
   "cost": 2,
   "x": 7,
   "y": 15,
   "kind": "squad"
  },
  {
   "id": "squad_hq_lr_pio_late_con",
   "requires": [
    "squad_hq_lr_late_con"
   ],
   "cost": 0,
   "x": 7,
   "y": 14,
   "kind": "squad"
  },
  {
   "id": "squad_hq_lr_recon_late_con",
   "requires": [
    "squad_hq_lr_late_con"
   ],
   "cost": 1,
   "x": 7,
   "y": 16,
   "kind": "squad"
  },
  {
   "id": "squad_hq_lr_jag_late_con",
   "requires": [
    "squad_hq_lr_late_con"
   ],
   "cost": 2,
   "x": 8,
   "y": 14,
   "kind": "squad"
  },
  {
   "id": "squad_swe_recon_early_con",
   "requires": [],
   "cost": 6,
   "x": 0,
   "y": 23,
   "kind": "squad"
  },
  {
   "id": "squad_swe_rifle_early_con",
   "requires": [
    "squad_swe_recon_early_con"
   ],
   "cost": 1,
   "x": 1,
   "y": 23,
   "kind": "squad"
  },
  {
   "id": "squad_swe_jag_early_con",
   "requires": [
    "squad_swe_rifle_early_con"
   ],
   "cost": 4,
   "x": 1,
   "y": 24,
   "kind": "squad"
  },
  {
   "id": "squad_swe_mid_con",
   "requires": [
    "squad_swe_rifle_early_con"
   ],
   "cost": 1,
   "x": 2,
   "y": 23,
   "kind": "squad"
  },
  {
   "id": "squad_swe_late_con",
   "requires": [
    "squad_swe_mid_con"
   ],
   "cost": 3,
   "x": 3,
   "y": 23,
   "kind": "squad"
  },
  {
   "id": "panzernest_krab",
   "requires": [
    "ford_v3000_eng"
   ],
   "cost": 2,
   "x": 7,
   "y": 11,
   "kind": "vehicle",
   "name": "Panzernest"
  },
  {
   "id": "inf_crate_fin",
   "requires": [],
   "cost": 0,
   "x": 0,
   "y": 8,
   "kind": "vehicle",
   "name": "Finnish Ammo Crate"
  },
  {
   "id": "ford_v3000_ammo",
   "requires": [
    "inf_crate_fin"
   ],
   "cost": 1,
   "x": 2,
   "y": 8,
   "kind": "vehicle",
   "name": "Ford V3000S (Supply)"
  },
  {
   "id": "ford_v3000_fuel",
   "requires": [
    "ford_v3000_ammo"
   ],
   "cost": 1,
   "x": 4,
   "y": 8,
   "kind": "vehicle",
   "name": "Ford V3000S (Fuel)"
  },
  {
   "id": "ford_v3000_eng",
   "requires": [
    "squad_engineer_mid_con"
   ],
   "cost": 1,
   "x": 5,
   "y": 11,
   "kind": "vehicle",
   "name": "Ford V3000S (Engineer)"
  }
 ]
};
