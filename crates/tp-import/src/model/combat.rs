//! What fighting needs: `combat.json`, creatures and their groups, and the map
//! rules of the manifest. Trigger trees (`action`, `ammo_type` and the like) are
//! kept as text: `damage` sums them up, and only a full trigger engine needs
//! more.

use super::*;

record! {
    /// `combat.json`. Numbers are those of normal quality, without force
    /// bonuses.
    pub struct Combat<'a> {
        entities: Map<EntityProtoId, CombatEntity<'a>>,
        /// Ammunition, guns and capsules.
        items: Map<ItemId, CombatItem<'a>>,
        /// Projectiles, streams, fires and so on, by name.
        effects: Map<String, Effect<'a>>,
    }
}

record! {
    /// `decrease` points come off first. `percent` is a fraction, 0 to 1; the
    /// same number in `prototypes.json` runs to 100.
    pub struct Resistance { decrease: f64, percent: f64 }
}
record! {
    pub struct Absorption { absolute: f64, proportional: f64 }
}
record! {
    pub struct Chance { min: f64, max: f64 }
}
record! {
    pub struct Loot<'a> {
        kind = "type": Option<Str<'a>>, name: ItemId, amount: Option<f64>, amount_min: Option<f64>,
        amount_max: Option<f64>, probability: Option<f64>, independent_probability: Option<f64>,
        shared_probability: Option<Chance>, extra_count_fraction: Option<f64>, affected_by_quality: bool,
    }
}
row! {
    /// Weights between two points are interpolated.
    pub struct SpawnWeight { evolution: f64, weight: f64 }
}
row! {
    pub struct SpawnRow { unit: EntityProtoId, weights: Vec<SpawnWeight> }
}
row! {
    /// Ticks at evolution 0 and at 1.
    pub struct Cooldown { calm: f64, evolved: f64 }
}
record! {
    pub struct AiSettings<'a> {
        destroy_when_commands_fail: bool, allow_try_return_to_spawner: bool, do_separation: Option<bool>,
        path_resolution_modifier: Option<f64>, size_in_group: Option<f64>, join_attacks: Option<bool>,
        strafe_settings: Option<Json<'a>>,
    }
}
named! {
    pub enum DamagePer: "" { Hit = "hit", Tick = "tick" }
}
record! {
    /// One line of the flattened damage of an attack.
    pub struct DamageRow<'a> {
        kind = "type": Option<Str<'a>>, amount: f64, per: Option<DamagePer>,
        /// Tiles, for damage over an area.
        radius: Option<f64>,
        repeat: Option<f64>, probability: Option<f64>,
        /// Effects it passes through, and the field it starts at.
        via: Vec<Str<'a>>, from: Option<Str<'a>>,
        lower_distance_threshold: Option<f64>, upper_distance_threshold: Option<f64>,
        lower_damage_modifier: Option<f64>, upper_damage_modifier: Option<f64>,
    }
}
record! {
    /// Ranges in tiles, times in ticks, speeds in tiles per tick.
    pub struct Attack<'a> {
        kind = "type": Option<Str<'a>>, range: f64, min_range: Option<f64>, min_attack_distance: Option<f64>,
        range_mode: Option<Str<'a>>, cooldown: f64, cooldown_deviation: f64, warmup: Option<f64>,
        damage_modifier: Option<f64>, ammo_consumption_modifier: Option<f64>, ammo_category: AmmoCategoryId,
        ammo_categories: Vec<AmmoCategoryId>, ammo_type: Option<Json<'a>>, turn_range: Option<f64>,
        fire_penalty: Option<f64>, health_penalty: Option<f64>, rotate_penalty: Option<f64>,
        threatening_asteroid_penalty: Option<f64>, movement_slow_down_factor: Option<f64>,
        movement_slow_down_cooldown: Option<f64>, activation_type: Option<Str<'a>>,
        lead_target_for_projectile_speed: Option<f64>, lead_target_for_projectile_delay: Option<f64>,
        use_shooter_direction: bool, true_collinear_ejection: bool, fluids: Option<Json<'a>>,
        fluid_consumption: Option<f64>,
        // where shots leave from
        projectile_center: Option<Velocity>, projectile_creation_distance: Option<f64>,
        projectile_creation_parameters: Option<Json<'a>>, projectile_creation_offsets: Option<Json<'a>>,
        projectile_orientation_offset: Option<f64>, apply_projection_to_projectile_creation_position: Option<bool>,
        source_direction_count: Option<u32>, source_offset: Option<Velocity>,
    }
}
record! {
    /// A prototype with health.
    pub struct CombatEntity<'a> {
        kind = "type": TypeId, in_use: bool, spawned: bool, max_health: f64, healing_per_tick: f64,
        resistances: Map<String, Resistance>, loot: Vec<Loot<'a>>,
        /// 1/256 tile around the centre, facing north.
        collision_box: Option<Box2>,
        collision_layers: Vec<Str<'a>>, collides_with_tiles_only: bool, not_colliding_with_itself: bool,
        military_target: bool, blocks_creatures: bool, blocks_characters: bool, damage: Vec<DamageRow<'a>>,
        attack = "attack_parameters": Option<Box<Attack<'a>>>,
        revenge = "revenge_attack_parameters": Option<Box<Attack<'a>>>,
        attack_reaction: Option<Json<'a>>, dying_trigger_effect: Option<Json<'a>>, action: Option<Json<'a>>,
        trigger_radius: Option<f64>, timeout: Option<f64>, call_for_help_radius: Option<f64>,
        distraction_cooldown: Option<f64>,
        // turrets
        rotation_speed: Option<f64>, turret_rotation_speed: Option<f64>, folding_speed: Option<f64>,
        preparing_speed: Option<f64>, prepared_speed: Option<f64>, starting_attack_speed: Option<f64>,
        ending_attack_speed: Option<f64>, prepare_range: Option<f64>, min_range: Option<f64>,
        manual_range_modifier: Option<f64>, attack_target_mask: Vec<Str<'a>>, ignore_target_mask: Vec<Str<'a>>,
        automated_ammo_count: Option<u32>, inventory_size: Option<u32>, gun: Option<Str<'a>>,
        fluid_buffer_size: Option<f64>, fluid_buffer_input_flow: Option<f64>, activation_buffer_ratio: Option<f64>,
        energy_source: Option<Json<'a>>, energy_per_shot: Option<Str<'a>>, start_attacking_only_when_can_shoot: bool,
        // creatures
        movement_speed: Option<f64>, distance_per_frame: Option<f64>, vision_distance: Option<f64>,
        min_pursue_time: Option<f64>, max_pursue_distance: Option<f64>,
        /// By pollutant.
        absorptions_to_join_attack: Map<String, f64>,
        spawning_time_modifier: Option<f64>, radar_range: Option<f64>, ticks_per_scan: Option<f64>,
        ai_settings: Option<Box<AiSettings<'a>>>,
        // nests
        result_units: Vec<SpawnRow>, spawning_cooldown: Option<Cooldown>, spawning_radius: Option<f64>,
        spawning_spacing: Option<f64>, max_count_of_owned_units: Option<u32>,
        max_count_of_owned_defensive_units: Option<u32>, max_friends_around_to_spawn: Option<u32>,
        max_defensive_friends_around_to_spawn: Option<u32>, absorptions_per_second: Map<String, Absorption>,
        max_richness_for_spawn_shift: Option<f64>, max_spawn_shift: Option<f64>,
        // the large ones
        patrolling_speed: Option<f64>, attacking_speed: Option<f64>, enraged_speed: Option<f64>,
        investigating_speed: Option<f64>, enraged_duration: Option<f64>, territory_radius: Option<f64>,
        acceleration_rate: Option<f64>, update_effects: Option<Json<'a>>,
        update_effects_while_enraged: Option<Json<'a>>, hurt_thresholds: Vec<f64>, turn_radius: Option<f64>,
        patrolling_turn_radius: Option<f64>, forward_overlap: Option<f64>, forward_padding: Option<f64>,
        backward_padding: Option<f64>,
        // asteroids
        mass: Option<f64>, damage_per_hp: Option<f64>, overkill_fraction: Option<f64>,
        emissions_per_second: Map<String, f64>,
    }
}
record! {
    pub struct CombatItem<'a> {
        kind = "type": Option<Str<'a>>, damage: Vec<DamageRow<'a>>,
        // ammunition
        ammo_type: Option<Json<'a>>, ammo_category: AmmoCategoryId, magazine_size: Option<f64>, reload_time: Option<f64>,
        // guns
        attack = "attack_parameters": Option<Box<Attack<'a>>>,
        // capsules
        capsule_action: Option<Json<'a>>,
    }
}

/// A projectile, stream, beam, fire, sticker or trigger. The format leaves its
/// fields open (whatever the prototype has), so they are kept by name.
#[derive(Clone, Default, Debug)]
pub struct Effect<'a> {
    pub kind: String,
    pub fields: Map<String, Json<'a>>,
}
impl<'a> Effect<'a> {
    pub fn get(&self, field: &str) -> Option<Json<'a>> {
        self.fields.binary_search_by(|f| f.0.as_str().cmp(field)).ok().map(|i| self.fields[i].1)
    }
    pub fn number(&self, field: &str) -> Option<f64> {
        self.get(field)?.0.get().parse().ok()
    }
}
impl<'de> De<'de> for Effect<'de> {
    fn de<D: Deserializer<'de>>(d: D, cx: &Cx) -> Result<Self, D::Error> {
        let mut fields = Map::<String, Json>::de(d, cx)?;
        let at = fields.0.iter().position(|f| f.0 == "type");
        let kind = at.map(|i| fields.0.remove(i).1 .0.get().trim_matches('"').to_string());
        let kind = kind.ok_or_else(|| serde::de::Error::custom("effect without type"))?;
        Ok(Effect { kind, fields })
    }
}

// --- creatures ------------------------------------------------------------------

named! {
    pub enum CommandKind: "command" {
        Attack = "attack", AttackArea = "attack_area", BuildBase = "build_base", Compound = "compound", Flee = "flee",
        GoTo = "go_to_location", Group = "group", Stop = "stop", Wander = "wander",
    }
}
named! {
    pub enum Distraction: "distraction" {
        None = "none", ByEnemy = "by_enemy", ByAnything = "by_anything", ByDamage = "by_damage",
    }
}
named! {
    pub enum MovingState: "moving_state" {
        Stale = "stale", Moving = "moving", Adaptive = "adaptive", Stuck = "stuck",
    }
}
named! {
    pub enum GroupState: "group_state" {
        Gathering = "gathering", Moving = "moving", Pathfinding = "pathfinding",
        AttackingTarget = "attacking_target", AttackingDistraction = "attacking_distraction",
        Wander = "wander_in_group", Finished = "finished",
    }
}
named! {
    pub enum CompoundKind: "compound_command" { And = "logical_and", Or = "logical_or", Last = "return_last" }
}
record! {
    pub struct PathFlags {
        allow_destroy_friendly_entities: bool, allow_paths_through_own_entities: bool, cache: Option<bool>,
        prefer_straight_paths: bool, low_priority: bool, no_break: bool,
    }
}
record! {
    /// An order to a creature or group. Which fields are set depends on `kind`.
    pub struct Command {
        kind = "type": Option<CommandKind>, distraction: Option<Distraction>, target: Option<Ref>, from: Option<Ref>,
        destination: Option<Pos>, destination_entity: Option<Ref>, radius: Option<f64>, ticks_to_wait: Option<u64>,
        wander_in_group: Option<bool>, ignore_planner: bool, pathfind_flags: Option<PathFlags>,
        /// Id in `unit_groups.jsonl`.
        group: Option<u64>,
        use_group_distraction: bool, structure_type: Option<CompoundKind>, commands: Vec<Command>,
    }
}
impl Refs for Command {
    fn each(&self, f: &mut dyn FnMut(Ref)) {
        [self.target, self.from, self.destination_entity].into_iter().flatten().for_each(&mut *f);
        self.commands.each(f);
    }
}
record! {
    /// What a creature is about. No `command` of its own means it follows its
    /// group's; an idle guard of a nest wanders.
    pub struct Conduct {
        nest: Option<Ref>, group: Option<u64>, moving_state: Option<MovingState>, command: Option<Command>,
        distraction_command: Option<Command>,
    }
}
impl Refs for Conduct {
    fn each(&self, f: &mut dyn FnMut(Ref)) {
        self.nest.each(f);
        self.command.each(f);
        self.distraction_command.each(f);
    }
}
record! {
    pub struct UnitGroup {
        id: u64, force: ForceId, state: Option<GroupState>, moving_state: Option<MovingState>, x: i32, y: i32,
        /// Including those of groups inside this one.
        members: Vec<Ref>,
        /// The group this one belongs to.
        group: Option<u64>,
        command: Option<Command>, distraction_command: Option<Command>, script_driven: bool,
    }
}

// --- map rules ------------------------------------------------------------------

record! {
    /// Shares and pollution units. How often it spreads is not stated.
    pub struct PollutionRules {
        enabled: bool, diffusion_ratio: f64, min_to_diffuse: f64, ageing: f64, expected_max_per_chunk: f64,
        min_to_show_per_chunk: f64, min_pollution_to_damage_trees: f64, pollution_with_max_forest_damage: f64,
        pollution_per_tree_damage: f64, pollution_restored_per_tree_damage: f64,
        enemy_attack_pollution_consumption_modifier: f64,
    }
}
record! {
    /// `time_factor` is per second, not per tick.
    pub struct EvolutionRules { enabled: bool, time_factor: f64, destroy_factor: f64, pollution_factor: f64 }
}
record! {
    /// Distances in chunks, times in ticks.
    pub struct ExpansionRules {
        enabled: bool, min_expansion_distance: f64, max_expansion_distance: f64, settler_group_min_size: f64,
        settler_group_max_size: f64, min_expansion_cooldown: f64, max_expansion_cooldown: f64,
        friendly_base_influence_radius: f64, enemy_building_influence_radius: f64, building_coefficient: f64,
        other_base_coefficient: f64, neighbouring_chunk_coefficient: f64, neighbouring_base_chunk_coefficient: f64,
        max_colliding_tiles_coefficient: f64, build_base_unit_dispatch_cooldown: f64,
    }
}
record! {
    pub struct GroupRules {
        min_group_gathering_time: f64, max_group_gathering_time: f64, max_wait_time_for_late_members: f64,
        min_group_radius: f64, max_group_radius: f64, max_member_speedup_when_behind: f64,
        max_member_slowdown_when_ahead: f64, max_group_slowdown_factor: f64, max_group_member_fallback_factor: f64,
        member_disown_distance: f64, tick_tolerance_when_member_arrives: f64, max_gathering_unit_groups: f64,
        max_unit_group_size: f64,
    }
}
record! {
    pub struct AsteroidRules { spawning_rate: f64, max_ray_portals_expanded_per_tick: f64 }
}
record! {
    /// `map_settings` of the manifest. `false` is left out there.
    pub struct Rules {
        pollution: Option<PollutionRules>, enemy_evolution: Option<EvolutionRules>,
        enemy_expansion: Option<ExpansionRules>,
        /// Since format 3.
        unit_group: Option<GroupRules>,
        asteroids: Option<AsteroidRules>,
    }
}
