{
    "dry_run": False,
    "in_place": False,
    "backup_style": "separate",
    "backup_location": "backups/%y-%m-%d_%H.%M.%S",

    "src_path": "${PROJECT_NAME}",
    "dest_path": "${PROJECT_ANDROID}",
    "rename_non_ascii": True,
    "rescale_coordinates": True,
    "comments_style": "none",
    "resize_images": True,

    "old_virtual_root": "${PROJECT_NAME}",
    "new_virtual_root": "${PROJECT_NAME}",
    "exclude_patterns": [
        "**.rpyc",
        "**/Thumbs.db",
        "**/.DS_Store",
        "**._rpy",
    ],
    # Префикс указан в virtual_root. Правило работает с путём внутри папки мода.
    "path_rewrite_rules": [
        ("", "**", ""),
    ],
    "extra_files": [
        ("ESTool/sprites_lol.rpy", "/"),
    ],
}
