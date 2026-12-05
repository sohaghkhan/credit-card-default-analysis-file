# Credit Card Default Analysis

This project explores credit card payment defaults using a Python notebook and a Power BI dashboard. It examines default rates across customer segments and compares bills, payments, and repayment status over six months.

## Files

| File | Purpose |
| --- | --- |
| [Power BI project](Credit_Card_Default/Credit_Card_Default.pbip) | Opens the report and its semantic model in Power BI Desktop. |
| [Analysis notebook](notebooks/credit_card_default_analysis.ipynb) | Covers data checks, exploratory analysis, correlation, and a chi-square test. |
| [requirements.txt](requirements.txt) | Lists the Python dependencies. |
| [build.py](build.py) | Regenerates the Power BI project and creates a separate Power BI ZIP when run from the repository root. |

## Open the dashboard

1. Download or clone the repository. Keep the report and semantic model folders next to the `.pbip` file.
2. Open `Credit_Card_Default/Credit_Card_Default.pbip` in Power BI Desktop on Windows.
3. Select **Home > Refresh** to download the dataset from UCI. If prompted for credentials for `archive.ics.uci.edu`, choose **Anonymous**.
4. Use the **Credit Card Default Overview**, **Customer Segments**, and **Monthly Bills and Payments** tabs to explore the report.

With no filters applied, the expected totals are **30,000 customers**, **6,636 defaults**, and a **22.12% default rate**. See the [Power BI setup notes](Credit_Card_Default/START_HERE.txt) for additional details.

## Run the notebook

From the repository root, install the dependencies and start JupyterLab.

```bash
python -m pip install -r requirements.txt
python -m jupyterlab
```

Open `notebooks/credit_card_default_analysis.ipynb` and run the cells in order. The notebook fetches the dataset from UCI and requires internet access. If you installed the dependencies above, you can skip its first installation cell.

## Dataset

I-Cheng Yeh (2009), [Default of Credit Card Clients](https://doi.org/10.24432/C55S3H), UCI Machine Learning Repository. The dataset is licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The analysis renames source columns and groups selected fields for reporting.
