"""Windows release/deployment contract regression tests."""

from tools.release import check_windows_deployment as contract


def test_no_custom_nsis_shortcut_repair_hook():
    contract.test_no_custom_nsis_shortcut_repair_hook()


def test_no_prebuilt_shortcuts_are_bundled():
    contract.test_no_prebuilt_shortcuts_are_bundled()


def test_no_runtime_sensitive_user_paths_in_release_sources():
    contract.test_no_runtime_sensitive_user_paths_in_release_sources()


def test_tauri_uses_standard_per_user_nsis_and_external_sidecar():
    contract.test_tauri_uses_standard_per_user_nsis_and_external_sidecar()


def test_frontend_packaged_tauri_does_not_fall_back_to_dev_port():
    contract.test_frontend_packaged_tauri_does_not_fall_back_to_dev_port()


def test_sidecar_resolution_uses_tauri_external_bin_not_cwd():
    contract.test_sidecar_resolution_uses_tauri_external_bin_not_cwd()


def test_build_identity_is_logged():
    contract.test_build_identity_is_logged()


def test_build_stamp_is_invalidated_when_git_head_moves():
    contract.test_build_stamp_is_invalidated_when_git_head_moves()


def test_startup_phase_log_field_is_not_named_code():
    contract.test_startup_phase_log_field_is_not_named_code()


def test_a_terminal_failure_does_not_release_child_ownership():
    contract.test_a_terminal_failure_does_not_release_child_ownership()


# ── Credential containment ─────────────────────────────────────────


def test_sidecar_builder_never_stages_a_client_secret():
    contract.test_sidecar_builder_never_stages_a_client_secret()


def test_sidecar_builder_refuses_to_build_with_a_client_secret():
    contract.test_sidecar_builder_refuses_to_build_with_a_client_secret()


def test_frozen_build_rejects_a_client_secret():
    contract.test_frozen_build_rejects_a_client_secret()


def test_release_secret_scanner_exists_and_covers_known_patterns():
    contract.test_release_secret_scanner_exists_and_covers_known_patterns()


def test_staged_release_config_on_disk_has_no_secret():
    contract.test_staged_release_config_on_disk_has_no_secret()


# ── Startup lifecycle ──────────────────────────────────────────────


def test_main_window_is_created_visible():
    contract.test_main_window_is_created_visible()


def test_reveal_is_not_confined_to_the_single_instance_callback():
    contract.test_reveal_is_not_confined_to_the_single_instance_callback()


def test_production_csp_has_no_development_origin():
    contract.test_production_csp_has_no_development_origin()


def test_session_token_comes_from_the_os_csprng():
    contract.test_session_token_comes_from_the_os_csprng()


def test_readiness_is_protocol_based_not_a_substring_match():
    contract.test_readiness_is_protocol_based_not_a_substring_match()


def test_exit_does_not_depend_on_winning_a_lock_race():
    contract.test_exit_does_not_depend_on_winning_a_lock_race()


def test_session_token_is_never_logged():
    contract.test_session_token_is_never_logged()


def test_credential_store_is_fail_closed():
    contract.test_credential_store_is_fail_closed()


def test_the_only_installer_hook_is_the_user_data_deletion_hook():
    contract.test_the_only_installer_hook_is_the_user_data_deletion_hook()


def test_user_data_deletion_is_guarded_by_the_checkbox_and_skips_upgrades():
    contract.test_user_data_deletion_is_guarded_by_the_checkbox_and_skips_upgrades()


def test_user_data_deletion_targets_alfreds_data_and_never_ollama_models():
    contract.test_user_data_deletion_targets_alfreds_data_and_never_ollama_models()


def test_the_delete_app_data_checkbox_says_what_it_deletes():
    contract.test_the_delete_app_data_checkbox_says_what_it_deletes()


def test_no_fixture_unsets_the_live_mailbox_guard():
    """A fixture must redirect ALFRED_DATABASE_PATH, never unset it.

    `backend.app.main` binds a Repository at import time, so a fixture that
    deletes the variable and then reloads that module opens — and writes
    to — %LOCALAPPDATA%, the user's real mailbox. Two fixtures did, and the
    2026-11-09 suite run moved and rewrote the live database as a result.
    Restore `conftest.SESSION_DATABASE` instead.

    Exempt: tests whose subject IS the unset state. They must redirect
    LOCALAPPDATA to a tmp_path, which the review of this list enforces.
    """
    from pathlib import Path

    # This file is exempt because it contains the pattern it looks for.
    exempt = {"test_legacy_data_migration.py", Path(__file__).name}
    offenders: list[str] = []
    tests_dir = Path(__file__).resolve().parent
    for path in sorted(tests_dir.glob("test_*.py")):
        if path.name in exempt:
            continue
        for number, line in enumerate(
            path.read_text(encoding="utf-8").splitlines(), start=1
        ):
            if "delenv" in line and "ALFRED_DATABASE_PATH" in line:
                offenders.append(f"{path.name}:{number}")
    assert offenders == [], (
        "these unset the live-mailbox guard; redirect to "
        f"conftest.SESSION_DATABASE instead: {offenders}"
    )


def test_the_start_line_is_logged_after_single_instance_arbitration():
    contract.test_the_start_line_is_logged_after_single_instance_arbitration()
