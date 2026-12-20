---
title: "How much do dirty solar panels cost? A checkerboard A/B test"
seoTitle: "Cleaning solar panels: a checkerboard A/B test"
date: 2026-10-17
image: "./images/solar-cleaning/end-of-day.png"
description:
  "I hosed off every other solar panel on my roof and compared per-panel output
  the next day. The dirty panels produced about 22% less energy."
---

Dirty solar panels produce less energy. To find out how much, I hosed off half
the panels on my roof in a checkerboard pattern and compared both groups the
next day.

Compared with the clean panels, the dirty ones produced **about 22% less
energy**.

## Checkerboard cleaning pattern

My flat roof holds 11 panels, each paired with its own microinverter. Because
every panel runs independently, a weak panel cannot drag down its neighbors. The
monitoring app also logs energy per panel, so each panel supplies its own
measurement.

The obvious before-and-after test fails here. A whole-array wash compares one
day's output against the next, so shifts in haze, cloud cover, and temperature
blur the cleaning effect. A same-day comparison avoids that noise because every
panel sees the same sky at the same moment.

The layout of the split still matters. If a neighbor's tree shades one end of
the roof, splitting the array left against right mixes that shade into the
result. A checkerboard interleaves the two groups so every dirty panel sits
between clean ones. Any gradual variation across the roof then hits both groups
about equally, so cleaning remains the one consistent difference.

## What the panels produced

I hosed off every other panel, then recorded each panel's energy five times the
next day. By late afternoon, the checkerboard stood out clearly in the app,
where darker panels produced more:

![Per-panel energy for the day at 6:08 pm. Six clean panels in a checkerboard produced 1.70–1.76 kWh each, while five dirty panels produced 1.21–1.43 kWh.](./images/solar-cleaning/end-of-day.png)

Each row averages cumulative energy since sunrise across all panels in that
group:

| Time     | Clean (6 panels) | Dirty (5 panels) | Dirty ÷ clean |
| -------- | ---------------- | ---------------- | ------------- |
| 10:30 am | 102 Wh           | 79 Wh            | 77.1%         |
| 11:38 am | 290 Wh           | 234 Wh           | 80.9%         |
| 12:25 pm | 511 Wh           | 412 Wh           | 80.6%         |
| 1:15 pm  | 714 Wh           | 577 Wh           | 80.8%         |
| 6:08 pm  | 1,737 Wh         | 1,346 Wh         | 77.5%         |

Every clean panel beat every dirty panel at every reading. By 6:08 pm, the
lowest clean panel had generated 1.70 kWh, well ahead of the highest dirty panel
at 1.43 kWh. There are 462 ways to pick 6 panels out of 11 (`11 choose 6`), so
if cleaning had no effect, all 6 clean panels would finish on top only 1 time
in 462.

Because I lack per-panel readings from before the wash, I needed to check
whether the panels simply varied on their own. They did not: all six clean
panels clustered within 0.06 kWh of each other. If panel-to-panel differences
drove the gap, that spread would show up inside the clean group too.

## Low sun widens the gap

The gap shifted over the course of the day. Subtracting each reading from the
next gives dirty-panel output as a share of clean-panel output across three
windows:

- **Sunrise to 10:30 am:** 77%
- **10:30 am to 1:15 pm:** 81%
- **1:15 pm to 6:08 pm:** 75%

Dirt hurt most in the morning and late afternoon, when the sun sat low. At a
shallow angle, sunlight likely travels through a thicker path of dust before
reaching the cells.

## What cleaning recovers

At those 6:08 pm averages, 11 dirty panels would have produced about 14.8 kWh,
while 11 clean panels would have produced about 19.1 kWh. Cleaning recovered
roughly **4.3 kWh** in a single day, and the local electricity rate converts
that gap into dollars.

Systems with microinverters or optimizers already report per-panel output, so
the test takes nothing more than a hose. With one rinse of every other panel,
the next day's numbers show what dirt costs on that roof.
