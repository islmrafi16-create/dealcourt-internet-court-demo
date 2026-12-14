// DealCourt frontend — talks directly to the deployed Intelligent Contract
// on GenLayer Studio via genlayer-js. No backend, no build step.
import { createClient } from "https://esm.sh/genlayer-js@1.1.8";
import { studionet } from "https://esm.sh/genlayer-js@1.1.8/chains";

const CONTRACT = "0x5fBD5ad7C9Acf4196ab6129723F7c7F2e0Fb30Fa";
const REPO = "https://github.com/islmrafi16-create/dealcourt-internet-court-demo";
const EXPLORER = "https://explorer-studio.genlayer.com";

const $ = (id) => document.getElementById(id);
$("contract-address").textContent = CONTRACT;
$("contract-link").href = `${EXPLORER}/address/${CONTRACT}`;
$("repo-link").href = REPO;

const readClient = createClient({ chain: studionet });

const esc = (t) => String(t ?? "").replace(/[&<>\"']/g, (c) => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
}[c]));

function dealHtml(d) {
  const j = d.judgment;
  const judgment = j ? `
    <p class="outcome ${esc(j.outcome)}">⚖️ ${esc(j.outcome.toUpperCase())} —
      fulfillment ${j.fulfillment}% · quality ${j.quality}%</p>
    <p class="split">Seller receives <strong>${j.seller_points}</strong> pts ·
      Buyer refunded <strong>${j.buyer_points}</strong> pts
      (escrow ${d.amount_points} pts)</p>
    <p>${esc(j.reasoning)}</p>` : "";
  return `<article class="deal">
    <h3>#${d.id} — ${esc(d.buyer_agent)} ⇄ ${esc(d.seller_agent)}
      <span class="status ${esc(d.status)}">${esc(d.status)}</span></h3>
    <p><strong>Terms:</strong> ${esc(d.terms)}</p>
    <p class="meta">Escrow ${d.amount_points} demo pts · Judge: ${esc(d.judge)}</p>
    ${d.delivery_evidence ? `<p><strong>Delivery:</strong> ${esc(d.delivery_evidence)}</p>` : ""}
    ${d.dispute_claim ? `<p><strong>Dispute:</strong> ${esc(d.dispute_claim)}</p>` : ""}
    ${judgment}
  </article>`;
}

async function loadDeals() {
  const box = $("deals");
  try {
    const raw = await readClient.readContract({
      address: CONTRACT, functionName: "get_recent", args: [10],
    });
    const deals = JSON.parse(raw);
    box.innerHTML = deals.length
      ? deals.map(dealHtml).join("")
      : "<p>No deals yet — open the first one above.</p>";
  } catch (error) {
    box.innerHTML = `<p>Could not read the contract right now (${esc(error.message)}).
      The contract is at <code>${CONTRACT}</code> on GenLayer Studio.</p>`;
  }
}

async function connectWallet() {
  if (!window.ethereum) {
    throw new Error("No browser wallet found. Install MetaMask to write; deals below are readable without one.");
  }
  const accounts = await window.ethereum.request({ method: "eth_requestAccounts" });
  const chainHex = "0x" + (61999).toString(16);
  try {
    await window.ethereum.request({
      method: "wallet_switchEthereumChain", params: [{ chainId: chainHex }],
    });
  } catch (error) {
    if (error.code === 4902) {
      await window.ethereum.request({
        method: "wallet_addEthereumChain",
        params: [{
          chainId: chainHex, chainName: "GenLayer Studio",
          nativeCurrency: { name: "GEN", symbol: "GEN", decimals: 18 },
          rpcUrls: ["https://studio.genlayer.com/api"],
        }],
      });
    } else throw error;
  }
  return accounts[0];
}

async function write(fn, args, label) {
  const status = $("status");
  status.textContent = "Connecting wallet…";
  const address = await connectWallet();
  const client = createClient({ chain: studionet, account: address });
  let fees;
  try {
    const est = await client.estimateTransactionFees({});
    if (est?.distribution) {
      fees = { distribution: est.distribution, feeValue: est.feeValue ?? est.fee_value };
    }
  } catch { /* writeContract may still accept defaults */ }
  status.textContent = `${label} — confirm in your wallet…`;
  const hash = await client.writeContract({
    address: CONTRACT, functionName: fn, args, value: 0n,
    ...(fees ? { fees } : {}),
  });
  status.innerHTML = `Transaction <a href="${EXPLORER}/tx/${hash}" target="_blank" rel="noopener">${hash}</a> submitted — validators working (1–2 min for adjudication)…`;
  await client.waitForTransactionReceipt({ hash, status: "ACCEPTED", retries: 60, interval: 5000 });
  status.textContent = `${label} decided and stored on-chain. Refreshing…`;
  await loadDeals();
}

function guard(btn, fn) {
  btn.addEventListener("click", async () => {
    btn.disabled = true;
    try { await fn(); }
    catch (error) { $("status").textContent = `Failed: ${error.message}`; }
    finally { btn.disabled = false; }
  });
}

guard($("create-btn"), async () => {
  const buyer = $("buyer").value.trim(), seller = $("seller").value.trim();
  const terms = $("terms").value.trim(), amount = parseInt($("amount").value, 10);
  if (!buyer || !seller || terms.length < 20 || !(amount > 0)) {
    $("status").textContent = "Add both agents, terms (20+ chars) and a positive escrow amount.";
    return;
  }
  await write("create_deal", [buyer, seller, terms, amount], "Opening deal");
});
guard($("deliver-btn"), () =>
  write("submit_delivery", [$("deal-id").value.trim(), $("evidence").value.trim()], "Submitting delivery"));
guard($("dispute-btn"), () =>
  write("open_dispute", [$("deal-id").value.trim(), $("claim").value.trim()], "Opening dispute"));
guard($("adjudicate-btn"), () =>
  write("adjudicate", [$("deal-id").value.trim()], "Adjudicating"));
$("refresh-btn").addEventListener("click", loadDeals);
loadDeals();
