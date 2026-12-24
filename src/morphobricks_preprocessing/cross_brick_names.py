"""The entry kit every brick uses: names re-exported from their submodules (roadmap GR1).

The other bricks' source imports these from the submodules; they are the package's public API
(``__all__``). They are listed here, not in ``__init__``, to keep that file under the code
rules' line limit.
"""

from __future__ import annotations

from .consumer_guard import check_consumer_run, shipped_consumer
from .entry_errors import (
    InvalidSetting,
    MissingSetting,
    entry_setting_invalid,
    entry_setting_missing,
)
from .entry_record import (
    ENTRY_FILENAME,
    EntryIdentityWarning,
    EntryRecordError,
    EntryResult,
    brick_identity,
    build_record,
    check_entry_record,
    check_output_place,
    default_output,
    entry_error_json,
    identity_warning,
    output_files,
    publish,
    recorded_settings,
    resolver_part,
    reuse_or_refuse,
    run_folder_part,
    source_part,
    staging_folder,
    write_entry_record,
)
from .entry_settings import PLACEHOLDER
from .feature_definitions import definition_sha256
from .moved_settings import renamed_channels_problems, written_settings
from .run_inputs_request import BINARY_MASK_POLICIES

__all__ = [
    "ENTRY_FILENAME",
    "EntryIdentityWarning",
    "EntryResult",
    "brick_identity",
    "build_record",
    "check_entry_record",
    "check_output_place",
    "default_output",
    "identity_warning",
    "publish",
    "reuse_or_refuse",
    "staging_folder",
    "write_entry_record",
    "BINARY_MASK_POLICIES",
    "PLACEHOLDER",
    "InvalidSetting",
    "MissingSetting",
    "entry_error_json",
    "entry_setting_invalid",
    "entry_setting_missing",
    "output_files",
    "recorded_settings",
    "resolver_part",
    "run_folder_part",
    "source_part",
    "EntryRecordError",
    "check_consumer_run",
    "definition_sha256",
    "renamed_channels_problems",
    "shipped_consumer",
    "written_settings",
]
