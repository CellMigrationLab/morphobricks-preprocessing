- The settings file to fill (`settings_template`) writes the placeholder of a list setting inside a list
  (`channel_ids = ["<CHOOSE: DNA | ACTIN>"]`), so writing an offered value in its place works; before, one word
  was refused with "is not of type list[string]". `"all"` is offered for channel lists in a comment. A list
  that still holds a placeholder is refused as before: missing, or invalid beside other values.
