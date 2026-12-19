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

    "old_virtual_root": "",
    "new_virtual_root": "${PROJECT_NAME}",
    "exclude_patterns": [
        "**.rpyc",
        "**/Thumbs.db",
        "**/.DS_Store",
        "**._rpy",
    ],
    # ESTool переписывает пути в скриптах только для файлов, попавших под правило.
    "path_rewrite_rules": [
        ("/${PROJECT_NAME}/", "**", "/${PROJECT_NAME}/"),
    ],
    "extra_files": [
        ("ESTool/sprites_lol.rpy", "/"),
    ],
}
