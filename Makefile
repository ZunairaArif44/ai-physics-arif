# ai-physics-arif, final project (Zunaira Arif): one-command reproduction from the top folder.
#
#   pip install -r requirements.txt
#   make reproduce
#
# The project lives in week10/; this file only runs its targets there.

.PHONY: reproduce check

reproduce:
	$(MAKE) -C week10 reproduce

check:
	$(MAKE) -C week10 check
