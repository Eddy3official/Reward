import os
import random
import time
from beem import Steem
from beem.account import Account

# =========================================================================
# GITHUB ACTIONS REWARD CLAIM & STEEM TRANSFER DELAY
# =========================================================================
# Delays execution by a random 1 to 15 minutes (60 to 900 seconds)
# so runs do not hit at a fixed, predictable second.
reward_delay_seconds = random.randint(60, 900)

print("Cloudflare cron handshake cleared.")
print(
    f"Jitter activated: Sleeping for {reward_delay_seconds / 60:.1f} minutes "
    "before claiming rewards and transferring STEEM..."
)
time.sleep(reward_delay_seconds)
# =========================================================================

# 1. Configuration variables
SOURCE_ACCOUNT = "gikunju"
RECIPIENT_ACCOUNT = "blog.god"
TRANSFER_MEMO = "Automated STEEM transfer from @gikunju"

# Primary nodes come first; custom Cloudflare worker proxy is kept last as a fallback
STEEM_NODES = [
    "https://api.moecki.online",
    "https://api.campingclub.me",
    "https://api2.justyy.com",
    "https://api3.justyy.com",
    "https://steem-proxy.gikunju.workers.dev",
]

# 2. Extract private keys from environment / GitHub Secrets
MY_PRIVATE_POSTING_KEY = os.getenv("STEEM_POSTING_KEY")
MY_PRIVATE_ACTIVE_KEY = os.getenv("STEEM_ACTIVE_KEY")

if not MY_PRIVATE_POSTING_KEY and not MY_PRIVATE_ACTIVE_KEY:
    print("Error: Both STEEM_POSTING_KEY and STEEM_ACTIVE_KEY secrets are missing!")
    exit(1)

if not MY_PRIVATE_POSTING_KEY:
    print("Warning: STEEM_POSTING_KEY is missing; reward claiming will be skipped.")

if not MY_PRIVATE_ACTIVE_KEY:
    print("Warning: STEEM_ACTIVE_KEY is missing; STEEM transfer will be skipped.")

SIGNING_KEYS = [key for key in (MY_PRIVATE_POSTING_KEY, MY_PRIVATE_ACTIVE_KEY) if key]

try:
    print(f"Connecting to Steem nodes with fallback list ({len(STEEM_NODES)} endpoints)...")
    stm = Steem(node=STEEM_NODES, keys=SIGNING_KEYS)

    account = Account(SOURCE_ACCOUNT, blockchain_instance=stm)

    # ---------------------------------------------------------------------
    # Step A: Claim pending rewards (STEEM, SBD, VESTS) for @gikunju
    # ---------------------------------------------------------------------
    reward_steem = account["reward_steem_balance"]
    reward_sbd = account["reward_sbd_balance"]
    reward_vests = account["reward_vesting_balance"]

    print(
        f"Pending Rewards for @{SOURCE_ACCOUNT} -> "
        f"STEEM: {reward_steem}, SBD: {reward_sbd}, VESTS: {reward_vests}"
    )

    has_pending_rewards = (
        float(reward_steem) > 0
        or float(reward_sbd) > 0
        or float(reward_vests) > 0
    )

    if has_pending_rewards:
        if MY_PRIVATE_POSTING_KEY:
            print(f"Claiming accumulated rewards for @{SOURCE_ACCOUNT}...")
            account.claim_reward_balance(
                reward_steem=reward_steem,
                reward_sbd=reward_sbd,
                reward_vests=reward_vests,
            )
            print("Rewards successfully claimed!")
            # Refresh account data so newly claimed liquid balances are reflected
            account.refresh()
            time.sleep(3)
        else:
            print("Skipping reward claim because STEEM_POSTING_KEY is not set.")
    else:
        print("No pending rewards found to claim.")

    # ---------------------------------------------------------------------
    # Step B: Send all available liquid STEEM to @blog.god (SBD untouched)
    # ---------------------------------------------------------------------
    liquid_steem = account["balance"]  # Liquid STEEM in wallet
    liquid_sbd = account["sbd_balance"]  # Liquid SBD (intentionally left untouched)
    steem_amount = float(liquid_steem)

    print(
        f"Wallet Balances for @{SOURCE_ACCOUNT} -> "
        f"Liquid STEEM: {liquid_steem}, Liquid SBD: {liquid_sbd} (left untouched)"
    )

    if steem_amount > 0:
        if MY_PRIVATE_ACTIVE_KEY:
            print(
                f"Transferring {steem_amount:.3f} STEEM from @{SOURCE_ACCOUNT} "
                f"to @{RECIPIENT_ACCOUNT}..."
            )
            account.transfer(
                RECIPIENT_ACCOUNT,
                steem_amount,
                "STEEM",
                memo=TRANSFER_MEMO,
            )
            print(
                f"Successfully transferred {steem_amount:.3f} STEEM to @{RECIPIENT_ACCOUNT}!"
            )
        else:
            print(
                f"Found {liquid_steem} to transfer, but STEEM_ACTIVE_KEY is missing. "
                "Skipping transfer."
            )
    else:
        print("No liquid STEEM in wallet to transfer.")

except Exception as e:
    print(f"CRITICAL ERROR: Bot execution failed: {e}")
    exit(1)
