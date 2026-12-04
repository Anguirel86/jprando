# Using TypeAlias instead of type for Archipelago support
# TODO: Update once we can drop 3.11
import typing

from jprando.asm import assemble

Routine: typing.TypeAlias = assemble.ASMList[assemble.Instruction | str]  # noqa: UP040
