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
            commands::mod_rows,
            commands::form_spec,
            commands::form_apply,
            commands::list_remove,
            commands::list_move,
            commands::json_text,
            commands::json_use,
            commands::picture_take,
            commands::mod_try,
            commands::mod_zip,
            commands::convert_run,
            commands::convert_try,
            commands::open_doc,
            commands::translate_status,
            commands::translate_download,
            commands::translate_run,
            commands::game_pictures,
            commands::game_picture,
            commands::mod_picture,
            commands::index_load,
            commands::rig_open,
            commands::rig_new,
            commands::rig_save,
            commands::rig_check,
            commands::rig_picture,
            commands::rig_preview,
            commands::rig_import,
            commands::rig_export,
            commands::rig_mask_write,
            commands::rig_paint_write,
            commands::rig_paint_remove,
            commands::rig_fill_write,
            commands::rig_fill_use,
            commands::psd_bytes,
            commands::psd_write,
            commands::rig_ai_models,
            commands::rig_ai_fill,
            commands::rig_ai_stop,
            commands::rig_maps_write,
            commands::rig_mesh_write,
            commands::rig_mesh_remove,
            commands::rig_maps_remove,
        ])
        .build(tauri::generate_context!())
        .expect("SC Mod Studio couldn't start")
        .run(|app, event| {
            // the Studio closes: the live link ends (the game stops listening; a game no longer running leaves nothing)
            if let tauri::RunEvent::Exit = event {
                app.state::<commands::Studio>().end_live();
            }
        });
}
