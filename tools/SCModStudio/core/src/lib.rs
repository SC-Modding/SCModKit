//! SC Mod Studio's core, without a window: the game's archives (read only, in memory), game profiles, the Python
//! sidecar (the Mod Maker's core behind JSON over stdio) and the mod being worked on. The Tauri app (src-tauri)
//! puts commands over it; the tests run it on its own.
pub mod pickle;
pub mod live;
pub mod fills;
pub mod masks;
pub mod pictures;
pub mod profiles;
pub mod project;
pub mod rig;
pub mod rpa;
pub mod sidecar;
