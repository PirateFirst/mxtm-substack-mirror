# PayJoin v2 and Silent Payments over provisioner.quest: offshoot of sovereign_pathway.sovereignrelay.xyz

*End-to-end developer workflow outline*

Date: 2026-01-20

Canonical Substack URL: [https://mxtm.substack.com/p/payjoin-v2-and-silent-payments-over](https://mxtm.substack.com/p/payjoin-v2-and-silent-payments-over)

Type: podcast

Word count: 1898

Cover image (full-resolution original):

![Cover of PayJoin v2 and Silent Payments over provisioner.quest: offshoot of sovereign_pathway.sovereignrelay.xyz](../images/payjoin-v2-and-silent-payments-over.jpg)

Matched YouTube audio/video: [PayJoin v2 and Silent Payments over provisioner.quest: offshoot of sovereign_pathway.sovereignrelay](https://www.youtube.com/watch?v=L5TCR1bMOgg)

Substack audio backup: [https://api.substack.com/api/v1/audio/upload/1f378fab-8fa7-4e8b-9aa7-49b57a3363fe/src](https://api.substack.com/api/v1/audio/upload/1f378fab-8fa7-4e8b-9aa7-49b57a3363fe/src) (duration 18:45)

## Images in this post (originals on Substack)

![](https://substack-post-media.s3.amazonaws.com/public/images/ca62567e-18f1-4dce-b990-a1e9e8c3d163_848x1097.jpeg)

![](https://substack-post-media.s3.amazonaws.com/public/images/a281fce6-4c70-4f88-9529-8ac3a6d6518b_814x647.png)

![](https://substack-post-media.s3.amazonaws.com/public/images/85423f43-3e44-4155-9505-8cbc0410faba_842x373.png)

![](https://substack-post-media.s3.amazonaws.com/public/images/e7b2ad27-d1a1-42b7-8236-94f1a201da59_830x342.png)

## Text

Think of this as *transaction choreography without landlords*. The blockchain only sees the final bow.

### 0. Architectural Premise (Ground Rules)

Before steps, lock the axioms:

-

sovereignrelay.xyz
Canonical, public, minimally expressive
→ Nostr relay, Tor + Cloudflare dual-home, no provisioning logic.

-

provisioner.quest
Private, expressive, stateful
→ Negotiation, capability exchange, escrow logic, device empowerment.

-

Hard separation of concerns

 -

Relay = message transport + timestamp witness

 -

Provisioner = intent negotiation + cryptographic orchestration

 -

Bitcoin network = settlement only

No blockchain chatter until intent is finalized.

### 1. Identity & Capability Bootstrapping (Once per device)

#### 1.1 Root Identity

-

Master identity:

 -

Nostr pubkey (already sovereign)

 -

Bitcoin root xpub (never revealed)

-

Stored:

 -

Laptop (authoritative)

 -

Phones (empowered, not provisioned)

#### 1.2 Capability Tokens (Offline-resilient)

Each device holds:

-

A signed Capability Descriptor:

{ "can_negotiate": ["payjoin_v2", "silent_payment"], "can_sign": false, "can_forward": true, "expiry": null }

-

Signed by root key

-

Verifiable over Nostr events or local mesh

This is how an *old phone* becomes a fallback negotiator without custody.

### 2. Discovery Phase (Out-of-Band, No Blockchain)

#### 2.1 Receiver publishes rendezvous hints

Over sovereignrelay.xyz:

-

Nostr event (kind custom / ephemeral):

 -

Silent Payments scan key

 -

PayJoin v2 endpoint hint → provisioner.quest

 -

Supported policies (fee bounds, privacy class)

No addresses. No scripts. Just *possibility space*.

### 3. Silent Payments Address Derivation (Sender-side)

#### 3.1 Sender prepares payment

-

Sender wallet:

 -

Scans blockchain with Silent Payments protocol

 -

Derives one-time destination key locally

-

No contact yet.

-

No signal emitted.

This keeps Silent Payments *pure*:

>

the receiver still doesn’t know they’re being paid.

### 4. PayJoin v2 Negotiation (Off-chain, Private)

Now the dance begins.

#### 4.1 Sender opens negotiation channel

Via provisioner.quest:

-

Transport:

 -

HTTPS (Cloudflare) or

 -

Tor Onion (same API surface)

-

Auth:

 -

Nostr-signed session token

-

Payload:

{ "intent": "payjoin_v2", "psbt_template": "...", "silent_payment_commitment": "hash", "constraints": { "max_fee_rate": "...", "no_input_heuristics": true } }

#### 4.2 Receiver evaluates privately

-

Provisioner checks:

 -

Policy compatibility

 -

UTXO availability

 -

Timing constraints

-

No blockchain visibility yet.

-

Can happen on:

 -

Laptop

 -

Phone

 -

Air-gapped proxy device

### 5. Interactive PSBT Mutation (PayJoin v2)

#### 5.1 Receiver responds

-

Adds:

 -

One or more inputs

 -

Output randomization

-

Preserves:

 -

Silent Payments output

 -

Sender’s privacy invariants

Response:

{ "psbt_modified": "...", "receiver_commitment": "hash" }

#### 5.2 Sender validates

-

Verifies:

 -

No address reuse

 -

No fee griefing

 -

No heuristic leaks

-

Signs *their* inputs only.

No one has full custody. Ever.

### 6. Final Assembly & Broadcast

#### 6.1 Receiver finalizes

-

Signs receiver inputs

-

Assembles final transaction

#### 6.2 Broadcast strategy

Configurable:

-

Direct Bitcoin P2P

-

Tor-only broadcast

-

Third-party broadcaster (decoy)

At this moment:

>

The chain sees a boring transaction.
No PayJoin flag.
No Silent Payments signal.
No negotiator metadata.

### 7. Redundancy & Failover (The Sovereign Trick)

If the laptop disappears mid-flow:

-

Phone continues negotiation:

 -

Same capability token

 -

Same provisioner endpoint

-

If *all* devices drop:

 -

Intent expires gracefully

 -

No partial broadcast

 -

No privacy regression

Empowerment ≠ provisioning.
Nothing was “activated.”
Everything was *allowed*.

### 8. Post-Settlement Optionality

After confirmation:

-

Optional Nostr receipt event:

 -

Encrypted

 -

Non-correlatable

-

Optional local .md log:

 -

Stored on devices

 -

Syncs opportunistically

-

No cloud dependency.

-

No global index.

### 9. What This Achieves (Quietly)

-

PayJoin v2 without clearnet dependency

-

Silent Payments without address leakage

-

Negotiation without custodians

-

Devices without privilege escalation

-

Infrastructure without identity collapse

In short:

>

Provisioning negotiates.
Sovereignty settles.
The chain never learns your story.

PayJoin v2 (sometimes referred to as P2EP v2) is the next iteration of the PayJoin protocol, which is a privacy-enhancing technique for Bitcoin transactions. Let me break it down clearly:

#### 🔑 What PayJoin Is

-

PayJoin (P2EP): A type of Bitcoin transaction where both the sender and the receiver contribute inputs to the same transaction.

-

Goal: To break common blockchain analysis heuristics. Normally, analysts assume all inputs in a transaction belong to the same person. PayJoin disrupts this assumption, making it harder to trace ownership.

#### 🚀 What’s New in PayJoin v2

PayJoin v2 improves on the original protocol by:

-

Better Compatibility: Works more smoothly with modern wallets and services, reducing friction for adoption.

-

Improved Privacy: Expands the ways inputs can be combined, making it even harder for chain surveillance tools to detect PayJoin transactions.

-

Simplified Negotiation: Streamlines communication between sender and receiver, making the protocol easier to implement.

-

Resilience: Handles edge cases better (e.g., fee mismatches, transaction malleability issues).

#### ⚖️ Why It Matters

-

Privacy: Protects users from surveillance and extortion by obscuring transaction ownership patterns.

-

Security: Makes it harder for attackers to identify who controls which coins.

-

Adoption: With v2, more wallets and merchants can realistically integrate PayJoin without complex workarounds.

#### 📊 Context

About Silent Payments is another Bitcoin privacy technique that hides addresses by using cryptographic tricks. PayJoin v2 is complementary: Silent Payments protect *where* coins are sent, while PayJoin protects *who owns the inputs*. Together, they form part of a broader movement toward stronger Bitcoin privacy tools.

### Feature: PayJoin v2 ⚔️ Silent Payments

#### 🧩 How They Work Together

-

Silent Payments: Protects your *receiving side*—no one can track your balances or addresses.

-

PayJoin v2: Protects your *sending side*—no one can reliably link your inputs together.

-

Combined Effect: If widely adopted, Bitcoin transactions would look much more like cash exchanges: private, unlinkable, and resistant to surveillance.

### 🔑 Wallets Supporting PayJoin v2

-

Cake Wallet (v4.28.0) – First major mobile wallet to integrate PayJoin v2. No server required, simple setup.

-

Bull Bitcoin Wallet (Beta) – Adds serverless asynchronous PayJoin v2 support on Android, with iOS expected in 2025.

-

BTCPay Server – Merchants can enable PayJoin for invoices; users can pay via compatible wallets.

### 🔒 Wallets Supporting Silent Payments

-

Cake Wallet – Supports both sending and receiving Silent Payments.

-

BlueWallet – Integration for Silent Payments underway.

-

Wasabi Wallet – Known for privacy features, now experimenting with Silent Payments.

-

BitBox Wallet – Hardware wallet adding Silent Payment support.

-

Silentium – A proof‑of‑concept light wallet for Silent Payments, available as a PWA.

-

Dana Wallet & Shakesco Wallet – Smaller projects integrating Silent Payments.

Key Note: Silent Payments are easier to adopt since only the receiver’s wallet needs support. They’re especially useful for donations and recurring payments.

#### ⚖️ Comparison Table

Key Note: PayJoin v2 adoption is still limited because both sender and receiver wallets must support the protocol.

### ⚠️ Risks & Considerations

-

PayJoin v2: Adoption is slow; transactions require coordination. If one party doesn’t support it, fallback is a normal transaction.

-

Silent Payments: Still experimental; scanning for outputs can be resource‑intensive. Use caution with large funds until implementations mature.

### 🌐 What Nostr Is

-

Nostr: A decentralized, censorship‑resistant social protocol. It’s not a blockchain—it’s a relay‑based system where clients publish and subscribe to signed events.

-

Use Case: Often used for social media, messaging, and increasingly for Bitcoin payments (via Lightning and on‑chain integrations).

### 🔑 Could PayJoin v2 Work in Nostr?

-

Yes, in principle.

 -

PayJoin v2 requires negotiation between sender and receiver.

 -

Nostr could serve as the communication channel for this negotiation (instead of HTTP or direct wallet‑to‑wallet messaging).

 -

Example: A merchant publishes a PayJoin offer as a Nostr event; the buyer’s wallet responds with inputs via Nostr.

-

Benefit: Removes reliance on centralized servers, keeping PayJoin coordination censorship‑resistant.

-

Challenge: Wallets would need to integrate Nostr relays for PayJoin messaging, which adds complexity.

### 🔒 Could Silent Payments Work in Nostr?

-

Yes, but differently.

 -

Silent Payments don’t require negotiation—they only need the receiver’s silent address.

 -

Nostr could be used to *publish* silent payment addresses (like a profile field or event).

 -

Senders could then derive unique one‑time addresses without further interaction.

-

Benefit: Easy integration—Nostr becomes a decentralized directory for silent addresses.

-

Challenge: Wallets must handle scanning for outputs, which is resource‑intensive. Nostr itself doesn’t solve that.

### ⚖️ Synergy

-

PayJoin v2 + Nostr: Use Nostr relays for interactive negotiation.

-

Silent Payments + Nostr: Use Nostr profiles/events to distribute silent addresses.

-

Combined Effect: Nostr could become a privacy‑friendly hub for Bitcoin payments—social + financial in one protocol.

### 🚀 Real‑World Direction

-

Developers are already experimenting with Nostr + Lightning (NIP‑57, zaps). Extending this to on‑chain privacy tools like PayJoin v2 and Silent Payments is the logical next step.

-

Think of Nostr as the messaging layer, Bitcoin as the settlement layer, and PayJoin/Silent Payments as the privacy layer.

-

Nostr = decentralized communication fabric

-

Bitcoin = value transfer

-

PayJoin v2 / Silent Payments = privacy enhancements

PayJoin v2 and Silent Payments could both be implemented into Nostr, with Nostr acting as the communication and publishing layer. PayJoin v2 would use Nostr relays for negotiation between sender and receiver, while Silent Payments would use Nostr profiles/events to distribute silent addresses. Together, they would make Bitcoin payments over Nostr far more private and censorship‑resistant.

### 🔑 How Integration Would Work

#### PayJoin v2 + Nostr

-

Negotiation Layer: PayJoin v2 requires sender and receiver to exchange transaction details.

-

Nostr Role: Relays could carry these negotiation messages instead of HTTP servers.

-

Benefit: Removes reliance on centralized infrastructure, making PayJoin coordination censorship‑resistant.

-

Challenge: Wallets must integrate Nostr messaging, which adds complexity.

#### Silent Payments + Nostr

-

Publishing Layer: Silent Payments only need the receiver’s silent address.

-

Nostr Role: Receiver could publish their silent address in a Nostr profile or event.

-

Benefit: Easy adoption—senders don’t need Silent Payment support, only receivers.

-

Challenge: Wallets must handle scanning for outputs, which is resource‑intensive.

### ⚖️ Comparison Table

### 🚀 Synergy

-

PayJoin v2 protects the *sending side* (inputs).

-

Silent Payments protect the *receiving side* (outputs).

-

Nostr provides the decentralized communication fabric to tie them together.

-

Combined, this stack could make Bitcoin payments over Nostr resemble cash exchanges: private, censorship‑resistant, and unlinkable.

### ⚠️ Risks & Considerations

-

Technical Complexity: Wallets need to support both Bitcoin privacy protocols and Nostr messaging.

-

Performance: Silent Payments require heavy blockchain scanning; Nostr doesn’t solve this.

-

-

🏗️ Architecture Overview

Layer 1 – Communication (Nostr)

 -

Relays: Carry negotiation messages for PayJoin v2.

 -

Profiles/Events: Publish Silent Payment addresses.

 -

Benefit: Decentralized, censorship‑resistant messaging fabric.

Layer 2 – Settlement (Bitcoin)

 -

Blockchain: Records the final transaction.

 -

Inputs: Mixed via PayJoin v2.

 -

Outputs: Hidden via Silent Payments.

Layer 3 – Privacy Enhancements

 -

PayJoin v2: Protects sender side (inputs).

 -

Silent Payments: Protects receiver side (outputs).

 -

Combined: Both ends of the transaction obfuscated.

### 🔄 Flow Example

 -

Sender initiates payment → Nostr relay carries PayJoin negotiation.

 -

Receiver publishes Silent Payment address → Sender derives one‑time destination.

 -

Transaction constructed with mixed inputs (PayJoin) and hidden outputs (Silent Payments).

 -

Broadcast → Bitcoin blockchain records transaction, but analysis heuristics fail.

### ⚡ Why This Matters

 -

Resilient: No reliance on centralized servers.

 -

Private: Both inputs and outputs are shielded.

 -

Composable: Nostr acts as the glue between Bitcoin’s settlement and privacy layers.Adoption: Early experiments exist (Nostr + Lightning “zaps”), but on‑chain privacy integration is still experimental.

Thanks for reading MXTM’s Newsletter! Subscribe for free to receive new posts and PayPal.me/MartinChartrand to support my ongoing work financially.

#### 📝 Substack Note

Headline: Transaction Choreography Without Landlords

The blockchain should only see the final bow. Everything leading up to it belongs to you.

We are proposing a hard separation of concerns for sovereign value transfer:

1. The Signal (Nostr): Public, canonical, minimally expressive. A place for rendezvous hints, not identifiable addresses.

2. The Negotiation (Provisioner): Private, stateful, and offline-resilient. This is where PayJoin v2 and intent negotiation happen over Tor or HTTPS, with no blockchain chatter.

3. The Settlement (Bitcoin): The final truth.

By combining Silent Payments (sender derives destination locally) with PayJoin v2 (receiver adds inputs privately), we achieve a paradox: high-bandwidth coordination that results in a “boring” on-chain transaction.

The chain sees a payment. It doesn’t see the sender, the receiver, or the negotiation.

Provisioning negotiates. Sovereignty settles. The chain never learns your story.

#### ✖️ Short X Post

Think of this as transaction choreography without landlords.

Nostr handles the signal.

Provisioners handle the negotiation.

Bitcoin handles the settlement.

We combine Silent Payments and PayJoin v2 off-chain so that on-chain, the blockchain only sees the final bow.

No metadata. No heuristics. Just value transfer.

#### 🏷️ Hashtags

#Bitcoin #Privacy #Nostr #PayJoin #SilentPayments #Cypherpunk #Sovereignty
