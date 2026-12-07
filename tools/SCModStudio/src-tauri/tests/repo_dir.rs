//! 1.0.16 M17: a release build doesn't keep the folder it was built in (env!("CARGO_MANIFEST_DIR") is a string in the
//! exe, which package.ps1's path maps can't shorten): it finds the sidecar and the docs next to itself. A development
//! build still runs the sidecar's script from the repo. Run with `cargo test --release` for the release side.
#[test]
fn release_build_keeps_no_build_folder() {
    let repo = sc_mod_studio_lib::commands::repo_dir();
    if cfg!(debug_assertions) {
        assert!(repo.is_some(), "a development build finds the repo it was built in");
    } else {
        assert!(repo.is_none(), "a release build named {:?}", repo);
    }
}
