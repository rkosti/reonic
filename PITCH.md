# Reonic Site Visit Copilot — 5-Minute Live Demo & Pitch Script

Deck file: `Reonic_Site_Visit_Copilot_Pitch.pptx` (6 structured slides).

---

## 5-Minute Live Demo Flow (`http://localhost:8000`)

1. **0:00 – 0:45 | The Problem & Official Reonic Checklist (`Dev 03 — Asbestos + Conflicts`):**
   - Show Reonic's real `h360Offer` checklist (`checklist.example.en.json`, unmodified) loaded with 6 unsorted site photos and Mr. Krämer's transcript.
   - Optional 10-second trust touch: open **Verify arrival (2FA)** to show Vonage homeowner SMS verification.
   - Click **Fill checklist from visit**.

2. **0:45 – 2:15 | Grounded Answers, Multi-Part Photo Slots & High-Cost Hazards:**
   - Point to **Planner flags**: `high` priority **Possible asbestos (`TRGS 519` Tavily link)** on the corrugated `Eternit` roof and **Outdated meter cabinet (`VDE-AR-N 4100`)** on the Diazed screw fuses.
   - Click a `Photo` chip and a `01:15` quote chip to show instant visual inspection and smooth transcript scrolling/highlighting.

3. **2:15 – 3:45 | 1-Click Conflict Resolution, Camera-Roll Triage & Live Multi-Source Update:**
   - Switch filter to **Needs attention** (`Export blocked`).
   - Show the side-by-side **Conflict cards**:
     - Homeowner claimed *"small instantaneous heater under the sink"*, photo shows a **300 L storage tank** → click **Keep photo value** (`0 ms` deterministic update!).
     - Resolve the conservatory scaffolding conflict and Diazed cabinet conflict in two clicks.
   - Switch briefly to **`Dev 02 — Mr. Becker (Official Transcript 1)`** to highlight two out-of-the-box wins:
     - **Intra-transcript self-correction:** customer said *"ASAP"* at `00:55`, then settled on *"In 4–6 months"* at `26:50` — copilot picks `In 4-6 months`.
     - **Camera-Roll vs. Homeowner SMS:** `Nameplate` is missing, and copilot notes: *`Mentioned in transcript @ 09:11 — check consultant's camera roll first`* instead of bothering the customer!
   - Open **Ask homeowner via SMS** (Vonage), drop `edge_03_service_connection_box_pv_sticker.jpg` onto the missing `Service connection box` slot, or record a 5-second **Gradium STT** voice note — watch the checklist update live and unlock **Ready for planner (Export JSON)**.

4. **3:45 – 5:00 | How We Know It Works (`Evaluation benchmark` tab & Unseen OOD):**
   - Click **Evaluation benchmark** tab:
     - Show `dev` (`98.3%` field accuracy, `0` false flags) vs. one-shot untouched `holdout` (`100%` field accuracy, `100%` conflict & hazard recall, `100%` abstention on missing fields).
     - Load **`Holdout 02 (OOD) — Denkmalschutz & Slate`** or **`Holdout 03 (OOD) — Fernwärme Substation`** to show how the open `unlisted_hazard` channel + deterministic `rules.py` caught heritage protection and municipal district heating without either concept appearing in our prompts.
     - Close honestly with our known failure case (`dev_05` street-distance `Pantile` vs `Frankfurt pan` without a tile close-up).
