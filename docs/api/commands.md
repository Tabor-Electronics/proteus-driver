# Command table

The 989 symbolic command keys and their SCPI strings, plus the generated
`p.cmd.<subsystem>.<method>()` API built from them. The full list is in
[scpi_map.csv](https://github.com/Tabor-Electronics/proteus-driver/blob/main/docs/scpi_map.csv).

::: proteus_driver.commands

The generated API (`proteus_driver.generated`) is not listed here: it has one method per
key. In Python, `dir(p.cmd)` lists the subsystems and `help(p.cmd.trigger)` their methods.
