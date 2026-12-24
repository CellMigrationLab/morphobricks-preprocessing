- **For the other bricks:** four pieces of code that several bricks each kept a copy of.
  `check_consumer_run(inputs, package)` refuses a run that breaks the consumer manifest a brick
  ships, which `shipped_consumer(package)` reads; `written_settings(source)` and
  `renamed_channels_problems(settings, fix)` refuse a settings file that names an old key; and
  `definition_sha256(content)` hashes a feature's definition. Nothing existing changes.
