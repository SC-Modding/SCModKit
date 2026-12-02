// no console window behind the Studio in a release build
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

fn main() {
    if std::env::args().any(|a| a == "--selftest") {
        std::process::exit(sc_mod_studio_lib::selftest::run());
    }
    sc_mod_studio_lib::run();
}
