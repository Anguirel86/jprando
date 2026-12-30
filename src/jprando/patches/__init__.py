from jprando.asm import assemble

type Routine = assemble.ASMList[assemble.Instruction | str]
