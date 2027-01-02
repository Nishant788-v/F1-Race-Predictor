# PodiumPredict correlation atlas

Explore 68 pre-race features across 2,344 driver results from 115 Grands Prix in 2022–2026. Each figure uses the [verified Step 4 reports](../analysis/README.md#step-4-correlations-between-features). All 2,278 distinct pairs are retained, including the four with undefined coefficients.

## Open the explorer

Download [correlation_explorer.html](correlation_explorer.html) as a file or open your local copy. GitHub's source viewer displays the code. The downloaded file contains the data, styles and logic, so it works offline without a server.

```powershell
Start-Process -FilePath (Resolve-Path '.\data\visualizations\correlation_explorer.html').Path
```

Choose Pearson or Spearman. Hover for a quick reading, or select a cell to see the exact coefficient, feature IDs, classification and counts. Use **Detail view** for sticky feature labels and scroll across the matrix. Arrow keys move between visible cells after focusing the matrix.

Try searching for `avg_points_last_5` and choosing **Driver form** for rows and **Constructor strength** for columns. Set the minimum magnitude to 0.90. The matching points averages share 2,302 observations. Pearson is +0.9096 and Spearman is +0.9126. Switch methods to compare the same pair. **Reset filters** restores the overview.

The search matches row IDs and short labels. The threshold uses the absolute coefficient for the selected method. A positive threshold hides the diagonal, undefined coefficients and weaker matches. The list ranks up to 20 distinct pairs. Filtered cells appear dim. Amber crosses mark undefined values in the unfiltered view.

## Start with the eight groups

![Pearson group heatmap with mean absolute coefficients](pearson_group_heatmap.png)

![Spearman group heatmap with mean absolute coefficients](spearman_group_heatmap.png)

Each number is the average of the **absolute** coefficients for one combination of groups. Read the sequential scale from 0 to 1. For example, the Pearson average between driver form and grid performance is 0.481 across 45 combinations. A strong negative and a strong positive relationship both contribute a large magnitude.

The diagonal compares different features in the same group. The grid block contains 9 × 8 / 2 = 36 pairs and averages 0.485 for Pearson and 0.517 for Spearman. Each unordered pair contributes once. Undefined values are excluded. The heatmap mirrors the summaries for easier lookup.

## Read the signed matrices

Both plots use the same feature order, group boundaries and colour limits. **Blue** means the two numbers tend to move in opposite directions. **Red** means they tend to move together. The charcoal centre anchors zero, so equally strong positive and negative relationships occupy comparable positions on the scale. Colour does not indicate good or bad performance.

The [label key](feature_labels.csv) maps every axis label to its complete feature ID. A suffix of 5 or 10 gives the history window. SD means standard deviation. Track statistics use earlier appearances at that circuit. The [feature guide](../../docs/FEATURE_ENGINEERING.md) explains the individual eligibility rules.

### Pearson

[Open the zoomable Pearson SVG](pearson_heatmap.svg)

![Pearson feature correlation matrix](pearson_heatmap.png)

Pearson measures linear association. Average points and average finishing position over the previous five appearances have a correlation of −0.9105. A driver scoring more usually has a smaller finishing position number. P1 is better than P10.

### Spearman

[Open the zoomable Spearman SVG](spearman_heatmap.svg)

![Spearman feature correlation matrix](spearman_heatmap.png)

Spearman compares ranks. Equal observations share the average of their ranks. A relationship can be consistently increasing or decreasing even when the change is uneven. The same points and finish pair has a rank correlation of −0.9459. For driver and team mechanical DNF rates, Pearson is +0.7781 and Spearman is +0.4044. The measures use different history windows, and tied rates can affect the two methods differently.

An amber **×** means the coefficient cannot be calculated. On the 1,624 rows with prior constructor results at the circuit, the constructor's recent race count is always five. A constant has zero spread, so its correlation with each of four circuit results is undefined. A coefficient of zero would instead be a measured absence of linear or rank association.

## Compare the strongest pairs

Each chart orders distinct, defined pairs by Pearson magnitude within the stated direction. The signed bar starts at zero. The white marker and second coefficient show Spearman for the same pair. Every pair appears at most once in each chart. The positive and negative charts each show one side of the scale. The combined chart shows both.

![Top 15 positive Pearson pairs with Spearman comparisons](strongest_positive_correlations.png)

![Top 15 negative Pearson pairs with Spearman comparisons](strongest_negative_correlations.png)

![Top 20 absolute Pearson correlations with original signs](strongest_absolute_correlations.png)

## Review overlapping information

![Twenty-four potentially redundant pairs, grouped and compared across both methods](feature_redundancy.png)

The review list uses an absolute correlation of at least 0.90 under **either** method. Pearson flags 19 pairs, Spearman flags 21, and 16 meet both thresholds. That gives 24 unique pairs. Valid counts are driver-race records. Bars extend left for negative and right for positive values.

The strongest pair, valid racecraft and consistency counts, has Pearson +0.9941. Both require an eligible finish. Racecraft also requires a usable grid. DNF and finish rates have Pearson −0.9875 because they share a denominator and cover nearly complementary outcomes. A disqualification can count as a start without belonging to either outcome.

A shared definition or overlapping rolling window can produce a high correlation. A car's performance can also influence both grid and finish. Correlation alone cannot establish cause or future predictive value. Drivers recur, teammates share measurements and nearby windows reuse results. The 2,344 rows therefore represent fewer independent events. Keep all features until later testing on chronologically separated races. Fit any selection rule only on training data.

## Check observation coverage

![Shared valid observation counts for every pair](observation_coverage.png)

Each cell counts rows where **both** values exist. A first visit to a circuit often lacks track history while general driver form is available. Different pairs can therefore describe different samples. Darker cells have fewer observations. Lighter cells have more. The displayed scale starts at the observed minimum rounded down to the nearest hundred and ends at the total record count. Amber marks counts below the Step 4 minimum of 30.

The current off-diagonal counts range from 1,271 to 2,344. No pair falls below 30. The four undefined pairs have adequate counts but zero variation in one feature. No missing values were filled and no rows were removed globally.

## Regenerate and verify

Use Windows PowerShell from the repository root. The generator checks all report hashes and reuses the independent Step 4 verifier before writing only to this directory. Static exports use Matplotlib (tested with 3.11.0) alongside the existing NumPy and Pandas dependencies. The standalone HTML generator does not import Matplotlib. No Seaborn, Plotly, browser extension or CDN is required.

```powershell
python scripts/verify_feature_correlations.py
python scripts/visualize_correlations.py --all
python scripts/visualize_correlations.py --pearson
python scripts/visualize_correlations.py --spearman
python scripts/visualize_correlations.py --groups
python scripts/visualize_correlations.py --top
python scripts/visualize_correlations.py --redundancy
python scripts/visualize_correlations.py --coverage
python scripts/visualize_correlations.py --interactive
python scripts/test_visualize_correlations.py
python scripts/test_correlation_explorer.py
```

No arguments produces the same set as `--all`. Combine switches to refresh selected figures. The [visualization metadata](visualization_metadata.json) records input and output checksums and scales. Rendering can differ across Matplotlib or font versions. CI checks the data and committed figures without installing plotting software. Environments with Matplotlib also check rendered labels, positions and numerical annotations.
