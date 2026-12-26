- A program can mark a setting `"must_give": true` in its `entry_settings.json` (Spec ADR 0007 A16; owner decision of 26 December
  2026): the setting has a default, but a run that needs it and does not give it is refused with
  `ENTRY_SETTING_MISSING`, and the message shows the default as the usual value. Where the run does not need the setting, the
  default is used as before. `MissingSetting` has the new field `usual`, `SettingDeclaration` `must_give` and `usual_text`, and
  the notebook card says "Usual value" beside such a setting. No setting of this package is marked.
