# How to audit OutSide

## What each source can answer

The video records what the camera can see. The event provider records actions and selected player positions. The example links the two by period and an approximate match clock. It has no automatic frame-to-player identity join. The 40-second excerpt corresponds to first-half match time 34:44 to 35:24. Broadcast time, camera time and the provider's event clock can differ. Use event timestamps for action intervals, never for subframe movement measurements.

The complete tables refer to [StatsBomb Open Data](https://github.com/statsbomb/open-data), match 3869685. Periods 1–4 include extra time and added time. Shootout attempts are excluded. The period start offsets are 0, 45, 90 and 105 minutes. A row labelled minute 45 spans [45:00, 46:00). Period 1 minute 45 and period 2 minute 45 remain separate. A missing measurement is empty in CSV, null in JSON and a dash in the PDF. Zero has a measured meaning.

## Video measurements

Three pretrained football models run on the local workstation. OutSide samples a player view every 3 frames, pitch landmarks every 10 frames, and overlapping ball crops every 4 frames. The tracker combines kit colour, optical flow, positional prediction and one-to-one assignment. Detection IDs can fragment across edits and occlusions. The renderer retains the source dimensions and frame count. It displays boxes and IDs only when observations or short bridges support them.

The default pitch is 105 m by 68 m. This is a reference geometry, not a survey of the stadium. A planar homography maps the bottom centre of each player box to estimated ground coordinates. The camera fit needs at least six valid landmarks, a non-degenerate hull, at least 72% RANSAC inliers and sufficient coverage on both axes. Each accepted inlier is held out in turn. A median residual above 1.4 m or 80th percentile above 3.2 m rejects the fit. Points outside the field or too far from the landmark hull are discarded. Landmark consistency cannot establish true player position. Airborne balls stay in pixel coordinates.

The example in `examples/final-tracks.json.gz` stores pre-review track fragments and pitch landmarks. `examples/final-review.json` records the exact video hash, discarded segments, ID joins, selected identity labels, player boxes, blocked ball intervals and reviewed keyframes. Review coordinates use half the input pixel resolution. A confidence of one on an inserted key is a review sentinel. It is not a probability. `--example` refuses a different file. The footage-free `sample` route uses those same observations. Running the models from scratch can yield different fragments.

For custom review, start with a fresh video job. Use the source file hash as `input_sha256` and the digest of the exact `raw-tracks.json` as `raw_sha256`. Optional fields are `omit` (array of IDs), `join` (fragment ID to canonical ID), `labels`, `teams`, `exclude`, `cuts`, `hide_ball`, `boxes` and `ball`. Ranges are zero-based and half-open. Ball keys are [frame, x/2, y/2] and box keys are [frame, left/2, top/2, right/2, bottom/2]. Pass the file with `--review`. If rerunning the models changes the raw fingerprint, OutSide rejects these edits. The bundled example has its own pinned detection cache.

Ball samples bridge at most 0.21 seconds and 2.5% of picture width per frame. Gaps across declared cuts are never filled. Player boxes use short, smoothed bridges capped at the larger of three frames and 0.4 seconds. Frame counts in `vision.json` measure availability, not accuracy. The example has 1,089 of 1,200 frames with at least one player marker. Across 49 track labels, one player may have multiple labels. The ball has 280 detected samples, 46 reviewed keys, 454 interpolations and 420 unmarked frames. Of 120 pitch samples, 74 contribute camera fits with a median leave-one-out residual of 0.47 m. There are 798 projected player locations.

`proximity.csv` records clear nearest-player intervals using distance from the ball to the foot point scaled by player height. `review-queue.csv` suggests nearby changes where at least 70% of the intervening ball frames exist and the gap is no more than 2.5 seconds. These hypotheses are separate from the event pass and turnover tables.

## 1. Lines, spacing and compactness

A provider point (x, y) becomes (105x / 120, 68y / 80) metres in the attacking team's frame. The opposition view rotates by 180 degrees. Each team attacks toward increasing x. Keeper points are excluded. Open-play attacking actions in possession with 360 views are sampled at most once per team per second.

For 7–10 visible outfield players, sort by x. Test contiguous three-way partitions and minimize the sum of squared distances to each group's mean x. The back and middle groups each need 2–5 players and the front group 1–4. Adjacent means must be at least 3 m apart. The split is an instantaneous depth grouping, not a fixed formation.

- The back line is mean x of the deepest group. The gaps are consecutive differences of group means.
- Width is max y minus min y. Depth is max x minus min x. The compactness proxy is the enclosing rectangle's width times depth, calculated for each frame before taking its median.
- Main shape views require all ten outfield players. Minute medians also allow partial observations. Partial views can understate width or depth. `minutes.csv` has period, minute, team and phase keys, a sample count and a complete-view count. IP means in possession and OOP means out of possession.

In the example 2,632 eligible shapes populate 356 of 576 team-and-phase rows. Missing shape values remain blank even if pressures were recorded in that minute. `observed.json` holds the supporting positions. The camera-only `visible-shape.json` uses separate projected points and requires `--attack-right` to estimate the lines.

## 2. Pressure and regains

This PPDA definition uses opposition pass attempts starting at x ≤ 63 m in the opponent's own frame, divided by defensive actions at x ≥ 42 m in the pressing team's frame. This is the same 60% zone. Restarts count. Defensive actions are tackle duels, interceptions, dribbled-past events and non-offensive fouls. Pressure events are counted separately. A zero denominator gives an undefined ratio. Aggregate counts before dividing.

| Team | Opponent attempts | Actions | PPDA | Median pressure height | Responses within 5 s | Median observed delay |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Argentina | 420 | 43 | 9.77 | 42.88 m | 42 of 106 losses | 1.32 s |
| France | 481 | 40 | 12.03 | 50.14 m | 45 of 114 losses | 1.76 s |

Height is measured from the defending team's own goal. Delay measures time from an inferred loss to the next recorded pressure by that team within five seconds, limited by the next stoppage or change. The median is conditional on an observed response. It cannot measure physical sprint speed. Regains at x ≥ 70 m count as high regains.

## 3. Passing

`passes.csv` records every supplied attempt, including unsuccessful attempts and restarts. A provider pass without an outcome is complete. A recipient on an incomplete attempt may be an intended target. IDs and event UUIDs preserve identity even where the display uses a shorter name. Distance is straight-line displacement in metres.

The directed network counts completed passes with identified recipients. The PDF shows the eleven most frequent passers, placed by mean pass origin, and combines exchanges in both directions. Labels may be displaced for legibility. Use the CSV for exact values.

For each completed forward pass, fit opposition depth bands at release. Rotate into the passer's coordinates. A line must contain at least two opponents. The ball must start and end at least 1 m on opposite sides of the line's mean x, and the segment must intersect its visible lateral span. One pass can cross several lines. The headline counts passes with at least one crossing. Backward passes score zero when evaluated. Unavailable estimates are blank. The method cannot recover unseen defenders.

## 4. Positions and contact maps

`positions.csv` holds located actions by phase. `players.csv` contains arithmetic mean action positions per player and phase. A player's overall attempts, completions, losses, regains and contacts repeat on the two phase rows. Use one row per player for these totals. Recorded passes, shots, dribbles, recoveries, interceptions, miscontrols, dispossessions, completed receipts and clearances form the contact proxy. It does not count every physical touch. Sample density depends on event coding. Continuous movement, exact distance run and off-camera positions remain unmeasured.

## 5. Changes of control

For adjacent qualifying live actions by different teams in the same period within eight seconds, OutSide associates the last actor with the inferred loss and the next actor with the regain. It drops failed recoveries and failed receipts and resets at relevant restarts, stoppages, shots and balls out. A contested touch or unsuccessful pass can lead to an ambiguous attribution. These events describe transitions, not blame.

`turnovers.csv` includes both players, locations in each team's attacking coordinates, the following event sequence, number of passes and shot outcome up to ten seconds later or until possession changes or play stops. In this excerpt the last change begins at 35:12.890. The shot is at 35:22.647. Subtracting gives 9.757 seconds. The pass sequence is Molina → Mac Allister → Messi → Álvarez → Mac Allister → Di María.

## Limits on use

The analytic checks verify arithmetic, provenance and continuity on the supplied example. No ground-truth tracking benchmark was supplied. They cannot establish general detection accuracy on unfamiliar broadcasts. Review questionable events and names before relying on them. Continue to use licensed footage and follow the data provider's attribution and distribution terms.
