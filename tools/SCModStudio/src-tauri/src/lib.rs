//! SC Mod Studio: the window, its commands and --selftest, over the core (studio_core).
pub mod commands;
pub mod selftest;

use tauri::Manager;

pub fn run() {
    tauri::Builder::default()
        .plugin(tauri_plugin_dialog::init())
        .setup(|app| {
            let config = app.path().app_config_dir()?;
            app.manage(commands::Studio::new(config));
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![
            commands::studio_info,
            commands::templates,
            commands::profiles_list,
            commands::profile_add,
            commands::mod_new,
            commands::mod_open,
            commands::mod_save,
            commands::mod_check,
            commands::project_state,
        ])
        .run(tauri::generate_context!())
        .expect("SC Mod Studio couldn't start");
}
