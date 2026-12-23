import os

import pandas as pd
import matplotlib.pyplot as plt

from reportlab.lib.pagesizes import A4
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    Image,
    PageBreak
)
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import inch

from data_tools import (
    load_dataset,
    generate_business_summary
)


# ============================================================
# 1. CREATE PRODUCT CHART
# ============================================================

def create_product_chart(df, output_path):

    if (
        "Product" not in df.columns
        or
        "Revenue" not in df.columns
    ):
        return False

    product_revenue = (
        df.groupby("Product")["Revenue"]
        .sum()
        .sort_values(
            ascending=False
        )
    )

    plt.figure(
        figsize=(10, 6)
    )

    product_revenue.plot(
        kind="bar"
    )

    plt.xlabel(
        "Product"
    )

    plt.ylabel(
        "Revenue"
    )

    plt.title(
        "Revenue by Product"
    )

    plt.xticks(
        rotation=45,
        ha="right"
    )

    plt.tight_layout()

    plt.savefig(
        output_path,
        dpi=150,
        bbox_inches="tight"
    )

    plt.close()

    return True


# ============================================================
# 2. CREATE REGION CHART
# ============================================================

def create_region_chart(df, output_path):

    if (
        "Region" not in df.columns
        or
        "Revenue" not in df.columns
    ):
        return False

    region_revenue = (
        df.groupby("Region")["Revenue"]
        .sum()
        .sort_values(
            ascending=False
        )
    )

    plt.figure(
        figsize=(10, 6)
    )

    region_revenue.plot(
        kind="bar"
    )

    plt.xlabel(
        "Region"
    )

    plt.ylabel(
        "Revenue"
    )

    plt.title(
        "Revenue by Region"
    )

    plt.xticks(
        rotation=0
    )

    plt.tight_layout()

    plt.savefig(
        output_path,
        dpi=150,
        bbox_inches="tight"
    )

    plt.close()

    return True


# ============================================================
# 3. CREATE PDF REPORT
# ============================================================

def create_pdf_report(
    file_path,
    output_path="reports/data_analysis_report.pdf"
):

    # --------------------------------------------------------
    # Load dataset
    # --------------------------------------------------------

    df = load_dataset(
        file_path
    )


    # --------------------------------------------------------
    # Generate summary
    # --------------------------------------------------------

    summary = generate_business_summary(
        file_path
    )


    # --------------------------------------------------------
    # Create folders
    # --------------------------------------------------------

    os.makedirs(
        "reports",
        exist_ok=True
    )

    os.makedirs(
        "charts",
        exist_ok=True
    )


    # --------------------------------------------------------
    # Chart paths
    # --------------------------------------------------------

    product_chart_path = (
        "charts/report_product_revenue.png"
    )

    region_chart_path = (
        "charts/report_region_revenue.png"
    )


    # --------------------------------------------------------
    # Automatically create charts
    # --------------------------------------------------------

    product_chart_created = (
        create_product_chart(
            df,
            product_chart_path
        )
    )


    region_chart_created = (
        create_region_chart(
            df,
            region_chart_path
        )
    )


    # ========================================================
    # PDF DOCUMENT
    # ========================================================

    document = SimpleDocTemplate(

        output_path,

        pagesize=A4,

        rightMargin=40,

        leftMargin=40,

        topMargin=40,

        bottomMargin=40

    )


    styles = getSampleStyleSheet()


    title_style = styles["Title"]

    heading_style = styles["Heading2"]

    body_style = styles["BodyText"]


    elements = []


    # ========================================================
    # TITLE
    # ========================================================

    elements.append(

        Paragraph(
            "Data Analyst AI Report",
            title_style
        )

    )


    elements.append(
        Spacer(
            1,
            20
        )
    )


    elements.append(

        Paragraph(

            f"Dataset: "
            f"{os.path.basename(file_path)}",

            body_style

        )

    )


    elements.append(
        Spacer(
            1,
            20
        )
    )


    # ========================================================
    # EXECUTIVE SUMMARY
    # ========================================================

    elements.append(

        Paragraph(
            "Executive Summary",
            heading_style
        )

    )


    elements.append(
        Spacer(
            1,
            10
        )
    )


    summary_text = (

        f"The dataset contains "
        f"{summary.get('rows', 0):,} rows "
        f"and "
        f"{summary.get('columns', 0):,} columns."

    )


    elements.append(

        Paragraph(
            summary_text,
            body_style
        )

    )


    elements.append(
        Spacer(
            1,
            15
        )
    )


    # ========================================================
    # DATA QUALITY
    # ========================================================

    elements.append(

        Paragraph(
            "Data Quality",
            heading_style
        )

    )


    elements.append(
        Spacer(
            1,
            10
        )
    )


    missing_values = int(
        df.isnull().sum().sum()
    )


    duplicate_rows = int(
        df.duplicated().sum()
    )


    quality_data = [

        [
            "Metric",
            "Value"
        ],

        [
            "Rows",
            f"{len(df):,}"
        ],

        [
            "Columns",
            f"{len(df.columns):,}"
        ],

        [
            "Missing Values",
            f"{missing_values:,}"
        ],

        [
            "Duplicate Rows",
            f"{duplicate_rows:,}"
        ]

    ]


    quality_table = Table(

        quality_data,

        colWidths=[
            220,
            220
        ]

    )


    quality_table.setStyle(

        TableStyle([

            (
                "BACKGROUND",
                (0, 0),
                (-1, 0),
                colors.grey
            ),

            (
                "TEXTCOLOR",
                (0, 0),
                (-1, 0),
                colors.white
            ),

            (
                "GRID",
                (0, 0),
                (-1, -1),
                0.5,
                colors.grey
            ),

            (
                "PADDING",
                (0, 0),
                (-1, -1),
                8
            )

        ])

    )


    elements.append(
        quality_table
    )


    elements.append(
        Spacer(
            1,
            25
        )
    )


    # ========================================================
    # KPI TABLE
    # ========================================================

    elements.append(

        Paragraph(
            "Key Performance Indicators",
            heading_style
        )

    )


    elements.append(
        Spacer(
            1,
            10
        )
    )


    kpi_data = [

        [
            "Metric",
            "Value"
        ]

    ]


    if "total_revenue" in summary:

        kpi_data.append(

            [
                "Total Revenue",
                f"₹{summary['total_revenue']:,.2f}"
            ]

        )


    if "total_quantity" in summary:

        kpi_data.append(

            [
                "Total Quantity",
                f"{summary['total_quantity']:,}"
            ]

        )


    if "average_revenue" in summary:

        kpi_data.append(

            [
                "Average Transaction",
                f"₹{summary['average_revenue']:,.2f}"
            ]

        )


    kpi_table = Table(

        kpi_data,

        colWidths=[
            220,
            220
        ]

    )


    kpi_table.setStyle(

        TableStyle([

            (
                "BACKGROUND",
                (0, 0),
                (-1, 0),
                colors.grey
            ),

            (
                "TEXTCOLOR",
                (0, 0),
                (-1, 0),
                colors.white
            ),

            (
                "GRID",
                (0, 0),
                (-1, -1),
                0.5,
                colors.grey
            ),

            (
                "PADDING",
                (0, 0),
                (-1, -1),
                8
            )

        ])

    )


    elements.append(
        kpi_table
    )


    elements.append(
        Spacer(
            1,
            25
        )
    )


    # ========================================================
    # PRODUCT PERFORMANCE
    # ========================================================

    if "top_product" in summary:

        elements.append(

            Paragraph(
                "Product Performance",
                heading_style
            )

        )


        elements.append(
            Spacer(
                1,
                10
            )
        )


        product_text = (

            f"<b>Top Product:</b> "
            f"{summary['top_product']}<br/>"

            f"<b>Revenue:</b> "
            f"₹{summary['top_product_revenue']:,.2f}<br/>"

            f"<b>Revenue Share:</b> "
            f"{summary.get('top_product_revenue_percentage', 0):.1f}%"

        )


        elements.append(

            Paragraph(
                product_text,
                body_style
            )

        )


        elements.append(
            Spacer(
                1,
                20
            )
        )


    # ========================================================
    # PRODUCT CHART
    # ========================================================

    if product_chart_created:

        elements.append(

            Paragraph(
                "Revenue by Product",
                heading_style
            )

        )


        elements.append(
            Spacer(
                1,
                10
            )
        )


        elements.append(

            Image(

                product_chart_path,

                width=6.5 * inch,

                height=4 * inch

            )

        )


        elements.append(
            Spacer(
                1,
                20
            )
        )


    # ========================================================
    # REGION PERFORMANCE
    # ========================================================

    if "top_region" in summary:

        elements.append(

            Paragraph(
                "Regional Performance",
                heading_style
            )

        )


        elements.append(
            Spacer(
                1,
                10
            )
        )


        region_text = (

            f"<b>Top Region:</b> "
            f"{summary['top_region']}<br/>"

            f"<b>Revenue:</b> "
            f"₹{summary['top_region_revenue']:,.2f}"

        )


        elements.append(

            Paragraph(
                region_text,
                body_style
            )

        )


        elements.append(
            Spacer(
                1,
                20
            )
        )


    # ========================================================
    # REGION CHART
    # ========================================================

    if region_chart_created:

        elements.append(

            Paragraph(
                "Revenue by Region",
                heading_style
            )

        )


        elements.append(
            Spacer(
                1,
                10
            )
        )


        elements.append(

            Image(

                region_chart_path,

                width=6.5 * inch,

                height=4 * inch

            )

        )


        elements.append(
            Spacer(
                1,
                20
            )
        )


    # ========================================================
    # BUSINESS RECOMMENDATIONS
    # ========================================================

    elements.append(

        Paragraph(
            "Business Recommendations",
            heading_style
        )

    )


    elements.append(
        Spacer(
            1,
            10
        )
    )


    recommendations = []


    if "top_product" in summary:

        recommendations.append(

            f"Focus on the "
            f"{summary['top_product']} "
            f"product because it generates "
            f"the highest revenue."

        )


    if "lowest_product" in summary:

        recommendations.append(

            f"Investigate the performance of "
            f"{summary['lowest_product']} "
            f"because it has the lowest "
            f"product revenue."

        )


    if "top_region" in summary:

        recommendations.append(

            f"Continue strengthening the "
            f"{summary['top_region']} region "
            f"while investigating opportunities "
            f"in lower-performing regions."

        )


    if missing_values > 0:

        recommendations.append(

            "Review remaining missing values "
            "before using the dataset for "
            "critical business decisions."

        )


    if duplicate_rows > 0:

        recommendations.append(

            "Review duplicate records to ensure "
            "transactions have not been counted "
            "more than once."

        )


    for index, recommendation in enumerate(

        recommendations,

        start=1

    ):

        elements.append(

            Paragraph(

                f"{index}. {recommendation}",

                body_style

            )

        )


        elements.append(
            Spacer(
                1,
                8
            )
        )


    # ========================================================
    # BUILD PDF
    # ========================================================

    document.build(
        elements
    )


    return output_path