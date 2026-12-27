//! What travel between places needs: `space.json`, where platforms are on their
//! way, cargo pods, silos and requests per location.

use super::*;

named! {
    pub enum LocationKind: "" { Planet = "planet", Plain = "space-location" }
}
/// What drifts there: a whole asteroid, or a chunk ready for collecting.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Drifting {
    Asteroid(EntityProtoId),
    Chunk(AsteroidChunkId),
}
record! {
    /// `probability` per tick; `speed` in tiles per tick; `distance` 0 to 1
    /// along a connection.
    pub struct SpawnPoint { distance: f64, probability: f64, speed: f64, angle_when_stopped: f64 }
}
record! {
    pub struct AsteroidText<'a> {
        asteroid: Option<Str<'a>>, kind = "type": Option<Str<'a>>, probability: f64, speed: f64,
        angle_when_stopped: f64, spawn_points: Vec<SpawnPoint>,
    }
}
#[derive(Clone, Debug)]
pub struct AsteroidSpawn {
    pub what: Drifting,
    /// By distance. A location has a single one, at 0.
    pub points: Vec<SpawnPoint>,
}
impl<'de> De<'de> for AsteroidSpawn {
    fn de<D: Deserializer<'de>>(d: D, cx: &Cx) -> Result<Self, D::Error> {
        let t = AsteroidText::de(d, cx)?;
        let name = t.asteroid.ok_or_else(|| serde::de::Error::custom("asteroid spawn without a name"))?;
        let what = match t.kind.as_deref() {
            Some("asteroid-chunk") => Drifting::Chunk(Key::key(&name, cx)),
            None | Some("entity") => Drifting::Asteroid(Key::key(&name, cx)),
            Some(other) => {
                cx.unknown_value("asteroid spawn type", other.into());
                Drifting::Asteroid(EntityProtoId::NONE)
            }
        };
        let points = match t.spawn_points.is_empty() {
            false => t.spawn_points,
            true => vec![SpawnPoint {
                distance: 0.0,
                probability: t.probability,
                speed: t.speed,
                angle_when_stopped: t.angle_when_stopped,
            }],
        };
        Ok(AsteroidSpawn { what, points })
    }
}
record! {
    pub struct SpaceLocation {
        kind = "type": Option<LocationKind>, distance: f64, orientation: f64, gravity_pull: f64,
        /// Percent.
        solar_power_in_space: Option<f64>,
        fly_condition: bool, asteroid_spawn_influence: f64,
        asteroids = "asteroid_spawn_definitions": Vec<AsteroidSpawn>, surface_properties: Map<String, f64>,
    }
}
record! {
    /// `length` in km.
    pub struct SpaceConnection {
        from: LocationId, to: LocationId, length: f64,
        asteroids = "asteroid_spawn_definitions": Vec<AsteroidSpawn>,
    }
}
record! {
    /// `space.json`
    pub struct SpaceMap<'a> {
        locations: Map<LocationId, SpaceLocation>, connections: Map<RouteId, SpaceConnection>,
        /// The game's platform and asteroid constants, by name: numbers, boxes,
        /// and one formula as text.
        constants: Map<String, Json<'a>>,
    }
}

record! {
    /// Where a platform is going. The last three are inferred from the place it
    /// last visited, and absent when that says nothing.
    pub struct Travel {
        /// 1-based schedule record.
        target_record: Option<u32>,
        target: LocationId,
        /// What drag alone does at its weight and speed, tiles per tick squared.
        acceleration_without_thrust: f64,
        /// Only while on a connection; km.
        connection_length: Option<f64>, from_start: Option<f64>,
        /// 1 towards the connection's `to`, -1 towards its `from`.
        direction: Option<i32>,
        next_location: LocationId, remaining: Option<f64>,
    }
}
record! {
    pub struct Silo { parts_required: u32, launch_ready: bool, pod: Option<Ref> }
}

record! {
    pub struct Pod<'a> {
        id: u64, surface: u32, force: ForceId, x: i32, y: i32, state: Option<Str<'a>>,
        /// False while still waiting in its silo.
        in_flight: bool,
        origin: Option<Ref>, destination: Option<CargoDestination<'a>>, contents: Vec<ItemRow<'a>>,
        /// Ticks into the current stage.
        procession_tick: i64,
    }
}

/// Where requested goods are to come from.
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord)]
pub enum Origin {
    Any,
    Location(LocationId),
}
impl Key for Origin {
    fn key(name: &str, cx: &Cx) -> Self {
        match name {
            "any" => Origin::Any,
            _ => Origin::Location(Key::key(name, cx)),
        }
    }
}
record! {
    /// Counts have their section's multiplier in them. `min` 0 asks for nothing.
    pub struct Wanted {
        name: ItemId, quality: QualityId, min: Option<f64>, max: Option<f64>, minimum_delivery_count: Option<f64>,
    }
}
record! {
    /// What a platform hub or landing pad asks for.
    pub struct LocationRequests<'a> {
        id: u64, kind = "type": Option<Str<'a>>, surface: u32, from: Map<Origin, Vec<Wanted>>,
    }
}
