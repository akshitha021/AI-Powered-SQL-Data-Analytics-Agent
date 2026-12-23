# Power BI dashboard: step by step (about 45 minutes)

## 0. Prepare the data (2 min)
```
python -m sql_layer build data/dirty_sales.csv
python -m sql_layer forecast
python -m sql_layer seed-demo        # synthetic chat history, remove before showing real usage
python -m sql_layer alerts
python -m sql_layer export           # creates the bi_export folder with 14 CSV files
```

## 1. Load (5 min)
Power BI Desktop > Get data > Text/CSV. Load these from `bi_export`:
`fact_sales, dim_date, dim_product, dim_region, vw_monthly_kpi, vw_product_performance,
vw_region_performance, chat_logs, vw_chat_analytics, vw_top_questions, tickets,
forecast_results, forecast_metrics`.
Power Query: in `dim_date`, set `full_date` to type **Date**. In `chat_logs`, set `ts` to **Date/Time**.

## 2. Model (5 min)  - Model view, create these relationships (many-to-one, single direction)
- `fact_sales[date_key]` -> `dim_date[date_key]`
- `fact_sales[product_id]` -> `dim_product[product_id]`
- `fact_sales[region_id]` -> `dim_region[region_id]`

Right-click `dim_date` > Mark as date table > column `full_date`.
The chat and forecast tables stand alone, so leave them unrelated.

## 3. DAX measures (10 min)  - New measure
```
Total Revenue = SUM(fact_sales[revenue])
Units         = SUM(fact_sales[quantity])
Orders        = COUNTROWS(fact_sales)
Avg Order Value = DIVIDE([Total Revenue], [Orders])
Revenue LM    = CALCULATE([Total Revenue], DATEADD(dim_date[full_date], -1, MONTH))
MoM Growth %  = DIVIDE([Total Revenue] - [Revenue LM], [Revenue LM])

Chats         = COUNTROWS(chat_logs)
Resolution Rate % = DIVIDE(CALCULATE([Chats], chat_logs[status] = "resolved"), [Chats])
Escalation Rate % = DIVIDE(CALCULATE([Chats], chat_logs[status] = "escalated"), [Chats])
Open Tickets  = CALCULATE(COUNTROWS(tickets), tickets[status] <> "closed")
```

## 4. Pages (20 min)
**Page 1: Sales overview.** Cards: Total Revenue, Units, Orders, Avg Order Value, MoM Growth %.
Line chart: `dim_date[month_name]` (sort by `month`) x Total Revenue. Bar: `dim_product[product_name]` x Total Revenue.
Map or bar: `dim_region[region_name]`. Slicers: year, region, product.

**Page 2: Products and regions.** Matrix: product (rows) x region (columns) x Total Revenue with colour scale.
Table from `vw_product_performance`: revenue, share %, cumulative share % (the Pareto view).

**Page 3: Forecast.** Line chart from `forecast_results`: x = `week_start`, values = `actual` and `predicted`,
legend = `model` (filter kind = backtest). Table from `forecast_metrics` (model, MAE, MAPE, skill vs naive).
Line chart with `predicted`, `lower`, `upper` filtered to kind = future.

**Page 4: Chatbot health (your edge).** Cards: Chats, Resolution Rate %, Escalation Rate %, Open Tickets.
Line: `vw_chat_analytics[day]` x questions and resolved. Bar: `vw_top_questions` top 10 by `times_asked`.
Bar: same table, `times_unresolved` (the questions to fix first). Table: open `tickets` by severity.

## 5. Finish
Add a title and a short "what this shows" textbox on each page. Export screenshots to your README and
publish a PDF of the dashboard (File > Export > PDF) in the repo.

## Be honest about
- `seed-demo` chat rows are synthetic. State that on the chatbot page or use only real logs.
- Sales data is randomly generated: say "demo dataset", or load a real one (e.g. Superstore).
