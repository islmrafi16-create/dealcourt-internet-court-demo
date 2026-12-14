#!/usr/bin/env python3
"""Deploy DealCourt to GenLayer Studio and run a full demo deal lifecycle.

Usage:
    pip install genlayer-py
    CONTRIBUTOR_KEY_FILE=/path/to/private-key-file python scripts/deploy.py

The key file must contain only the hex private key of a wallet funded with
test GEN on Studio. The key is read into memory, never printed or stored.
Test GEN only — never use a wallet holding real assets. Escrow amounts in
the contract are simulated demo points, not funds.
"""

import json
import os
import sys
from pathlib import Path

from genlayer_py import create_account, create_client, studionet

ROOT = Path(__file__).resolve().parent.parent
CONTRACT = ROOT / "contracts" / "dealcourt.py"
DEPLOYMENT = ROOT / "deployment.json"

DEMO_DEAL = [
    "research-buyer-agent",
    "data-seller-agent",
    "Deliver a market research brief on GenLayer agent commerce covering: "
    "(1) how Internet Court adjudication works, (2) three named consortium "
    "partners and their roles, (3) one concrete dispute scenario with a "
    "proposed settlement. Minimum 400 words, with source links.",
    1000,
]
DEMO_EVIDENCE = (
    "Delivered brief (approx. 260 words) at https://example.com/brief — "
    "covers Internet Court adjudication and names GenLayer, MetaMask and "
    "Kleros, but the dispute-scenario section is only two sentences and "
    "source links are missing."
)
DEMO_CLAIM = (
    "The brief is well under the agreed 400-word minimum, omits the "
    "concrete dispute scenario with proposed settlement, and includes no "
    "source links as required by the terms."
)


def load_account():
    key_file = os.environ.get("CONTRIBUTOR_KEY_FILE")
    if not key_file:
        sys.exit("set CONTRIBUTOR_KEY_FILE to a file containing the deployer key")
    return create_account(Path(key_file).read_text().strip())


def tx_hex(tx) -> str:
    h = tx.hex() if hasattr(tx, "hex") else str(tx)
    return h if h.startswith("0x") else "0x" + h


def write(client, address, fn, account, args):
    est = client.estimate_transaction_fees_for_write(
        address=address, function_name=fn, account=account, args=args, value=0
    )
    fees = {"distribution": est["distribution"], "feeValue": est["feeValue"]}
    tx = client.write_contract(
        address=address, function_name=fn, account=account,
        args=args, value=0, fees=fees,
    )
    h = tx_hex(tx)
    print(f"{fn} tx: {h}")
    client.wait_for_transaction_receipt(
        h, wait_until="decided", interval=3000, retries=90, full_transaction=True
    )
    return h


def contract_address(receipt) -> str:
    data = receipt if isinstance(receipt, dict) else getattr(receipt, "__dict__", {})
    for key in ("contract_address", "contractAddress", "recipient", "to_address", "to"):
        value = data.get(key) if isinstance(data, dict) else None
        if value and str(value).startswith("0x") and len(str(value)) == 42:
            return str(value)
    raise SystemExit(f"contract address not in receipt; keys={list(data)}")


def main() -> None:
    client = create_client(chain=studionet)
    account = load_account()
    print(f"deployer: {account.address}")
    print(f"balance:  {client.get_balance(account.address) / 1e18:g} test GEN")

    code = CONTRACT.read_text()
    schema = client.get_contract_schema_for_code(code)
    print(f"schema ok: {json.dumps(schema)[:200]}...")

    if DEPLOYMENT.exists() and "--redeploy" not in sys.argv:
        deployment = json.loads(DEPLOYMENT.read_text())
        address = deployment["contract_address"]
        print(f"reusing deployed contract: {address}")
    else:
        est = client.estimate_transaction_fees()
        fees = {"distribution": est["distribution"], "feeValue": est["feeValue"]}
        deploy_tx = client.deploy_contract(code=code, account=account, args=[], fees=fees)
        deploy_hash = tx_hex(deploy_tx)
        print(f"deploy tx: {deploy_hash}")
        receipt = client.wait_for_transaction_receipt(
            deploy_hash, wait_until="decided", interval=3000, retries=60,
            full_transaction=True,
        )
        address = contract_address(receipt)
        print(f"contract:  {address}")
        deployment = {
            "network": "GenLayer Studio (studionet)",
            "chain_id": 61999,
            "rpc_url": "https://studio.genlayer.com/api",
            "contract_address": address,
            "deploy_tx": deploy_hash,
        }
        DEPLOYMENT.write_text(json.dumps(deployment, indent=2) + "\n")

    # Full demo lifecycle: create -> delivery -> dispute -> adjudicate.
    txs = {}
    txs["create_deal"] = write(client, address, "create_deal", account, DEMO_DEAL)
    count = client.read_contract(
        address=address, function_name="get_count", args=[], account=account
    )
    deal_id = str(int(count))
    print(f"demo deal id: {deal_id}")
    txs["submit_delivery"] = write(
        client, address, "submit_delivery", account, [deal_id, DEMO_EVIDENCE])
    txs["open_dispute"] = write(
        client, address, "open_dispute", account, [deal_id, DEMO_CLAIM])
    txs["adjudicate"] = write(client, address, "adjudicate", account, [deal_id])

    raw = client.read_contract(
        address=address, function_name="get_deal", args=[deal_id], account=account
    )
    deal = json.loads(raw)
    print("settled deal on-chain:")
    print(json.dumps(deal, indent=2))
    deployment["demo_deal_id"] = int(deal_id)
    deployment["demo_txs"] = txs
    deployment["demo_deal"] = deal
    DEPLOYMENT.write_text(json.dumps(deployment, indent=2) + "\n")
    print(f"wrote {DEPLOYMENT}")


if __name__ == "__main__":
    main()
