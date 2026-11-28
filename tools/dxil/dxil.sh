#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-or-later
# dxil.sh disasm <in.dxil> <out.ll>     dxc -dumpbin
# dxil.sh asm    <in.ll>   <out.dxil>   dxilasm: assemble, validate and sign a DXIL container
set -euo pipefail
here=$(cd -- "$(dirname -- "$0")" && pwd)
# shellcheck source=env.sh
. "$here/env.sh"
case ${1:-} in
    disasm) [[ $# -eq 3 ]] || { sed -n '3,4p' "$0" | sed 's/^# \{0,1\}//'; exit 1; }; dxil_disasm "$2" "$3" ;;
    asm)    [[ $# -eq 3 ]] || { sed -n '3,4p' "$0" | sed 's/^# \{0,1\}//'; exit 1; }; dxil_asm "$2" "$3" ;;
    *)      sed -n '3,4p' "$0" | sed 's/^# \{0,1\}//'; exit 1 ;;
esac
