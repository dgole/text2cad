# Hook hinge, first coupon (as printed 2026-12-16)

The first folding-arm coupon: the arm's root hooks over a pivot bar between
two ears and is held on by a spring finger. It was printed and worked, with
one defect: the relief pocket behind the spring finger cut into the bridge
between arm and heel, leaving 2.5 mm (about 30 MPa under a bottle), which
showed as a white stress line. It was replaced by the three-prong fork in
`../../hinge.py` without that defect being fixed first.

Recovered from session history after the working copy was overwritten.
`hinge.py` here is that script as it stood when printed. It is not run by
`build.py` (which only looks at the project's top level) and it will not run
from here as is: it reads the hinge keys in `config_hinge_block.txt`, which
are no longer in the project's `config.json`.

It lives on as `../../hook.py` (stages `hook_arm`, `hook_stub`, settings
`hook_*`), which was checked to build the identical parts before the bridge
was fixed. This folder is the record of what was printed.
