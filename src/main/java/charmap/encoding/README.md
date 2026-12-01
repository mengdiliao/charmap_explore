# Character encoding

CharacterEncoding.ch extracts an ASCII symbol at a signed index; missing positions use 128. extractCharacters returns the ordered projection. exactToken uses base 129 for fixed-length 1–8-symbol ASCII/MISSING tuples, so exact diagnostics do not overflow signed long. decodeToken supports base 129. Actual Joint CM uses the FNV-1a/mix mapping over symbols, not integer tuple encoding. Legacy token (base 257), pair and REF remain for historical experiments; the ABC benchmark does not add a Reference Joint CM.
