## ========== State transition flow ===========
# 1. Open - (Incident is created and awaiting attention.)

# 2. Acknowledged - (An engineer has accepted responsibility.)

# 3. Investigating - (Root-cause analysis and troubleshooting are in progress.)

# 4. Resolved - (A fix or workaround has been applied and the incident is considered resolved.)

# 5. Closed - (Resolution has been verified and the incident is formally closed.)


# Incident status transitions
ALLOWED_TRANSITIONS = {
    "open": {"acknowledged"},
    "acknowledged": {"investigating"},
    "investigating": {"resolved"},
    "resolved": {"closed", "investigating"},
    "closed": set(),
}
