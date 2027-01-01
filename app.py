"""Zephyrlink Fibre dashboard. Sarabjot Singh Kohli, Workora Data Analytics Task 5.
Built from the task kit's starter app. The data is made up for practice."""
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

HERE = Path(__file__).parent
DATA = HERE / 'data' if (HERE / 'data').is_dir() else HERE
st.set_page_config(page_title='Zephyrlink Fibre dashboard', layout='wide')


def inr(value):
    """Indian digit grouping: 6954510 -> 69,54,510."""
    whole = f'{value:.0f}'
    head, tail = whole[:-3], whole[-3:]
    parts = []
    while len(head) > 2:
        parts.insert(0, head[-2:])
        head = head[:-2]
    return ','.join(([head] if head else []) + parts + [tail])


@st.cache_data
def load():
    bills = pd.read_csv(DATA / 'monthly_bills.csv')
    customers = pd.read_csv(DATA / 'customers.csv', parse_dates=['SignupDate', 'ChurnDate'])
    plans = pd.read_csv(DATA / 'plans.csv')
    cities = pd.read_csv(DATA / 'cities.csv')
    customers = customers.merge(cities[['City', 'Region']], on='City', how='left')
    bills = (bills.merge(customers[['CustomerID', 'City', 'Region', 'ContractType', 'ChurnDate']],
                         on='CustomerID', how='left')
                  .merge(plans[['PlanID', 'PlanCategory']], on='PlanID', how='left'))
    bills['LeftThisMonth'] = bills['ChurnDate'].dt.strftime('%Y-%m') == bills['BillMonth']
    return bills


def month_label(month):
    return pd.Timestamp(month + '-01').strftime('%b %Y')


bills = load()
months = sorted(bills['BillMonth'].unique().tolist())

st.title('Zephyrlink Fibre: customers and revenue')
st.caption('Sarabjot Singh Kohli · Workora Data Analytics Task 5 · Made-up practice data')

# ---- filters -------------------------------------------------------------------------------
f1, f2, f3 = st.columns([2, 1, 1])
start, end = f1.select_slider('Months', options=months, value=(months[0], months[-1]), format_func=month_label)
regions = f2.multiselect('Region', sorted(bills['Region'].unique().tolist()), placeholder='All regions')
categories = f3.multiselect('Plan category', ['Basic', 'Standard', 'Premium', 'Ultra'], placeholder='All categories')

view = bills[(bills['BillMonth'] >= start) & (bills['BillMonth'] <= end)]
if regions:
    view = view[view['Region'].isin(regions)]
if categories:
    view = view[view['PlanCategory'].isin(categories)]
if view.empty:
    st.warning('No bills match these filters. Clear a filter to see data.')
    st.stop()

# ---- KPI cards -----------------------------------------------------------------------------
revenue = view['AmountINR'].sum()
active = view.loc[view['BillMonth'] == end, 'CustomerID'].nunique()
churn = view.loc[view['LeftThisMonth'], 'CustomerID'].nunique() / view['CustomerID'].nunique() * 100
ticket = revenue / len(view)

k1, k2, k3, k4 = st.columns(4)
k1.metric('Total revenue', f'₹{inr(revenue)}')
k2.metric(f'Active users ({month_label(end)})', inr(active))
k3.metric('Churn %', f'{churn:.2f}%')
k4.metric('Avg ticket size', f'₹{ticket:,.2f}')
st.caption('Churn % = customers who left in the selected months ÷ customers billed in them. '
           'Avg ticket size = revenue ÷ number of bills.')

# ---- charts --------------------------------------------------------------------------------
BLUE, ORANGE = '#0072B2', '#D55E00'   # blue = revenue, orange = churn


def bar(data, x, y, title, colour, fmt, order='-y'):
    base = alt.Chart(data).encode(
        x=alt.X(f'{x}:N', sort=order, title=None, axis=alt.Axis(labelAngle=0 if len(data) < 7 else -45)),
        y=alt.Y(f'{y}:Q', title=None),
        tooltip=[alt.Tooltip(f'{x}:N'), alt.Tooltip(f'{y}:Q', format=fmt)])
    return (base.mark_bar(color=colour)).properties(title=title, height=300)


def churn_by(column):
    billed = view.groupby(column)['CustomerID'].nunique()
    left = view[view['LeftThisMonth']].groupby(column)['CustomerID'].nunique()
    return (left.reindex(billed.index, fill_value=0) / billed * 100).rename('Churn').reset_index()


monthly = view.groupby('BillMonth', as_index=False)['AmountINR'].sum()
monthly['Month'] = monthly['BillMonth'].map(month_label)
monthly['Lakh'] = monthly['AmountINR'] / 1e5
st.altair_chart(bar(monthly, 'Month', 'Lakh', 'Revenue by month (₹ lakh)', BLUE, '.2f', order=None),
                width='stretch')

region = view.groupby('Region', as_index=False)['AmountINR'].sum()
region['Lakh'] = region['AmountINR'] / 1e5
left_col, right_col = st.columns(2)
left_col.altair_chart(bar(region, 'Region', 'Lakh', 'Revenue by region (₹ lakh)', BLUE, '.2f'),
                      width='stretch')
right_col.altair_chart(bar(churn_by('PlanCategory'), 'PlanCategory', 'Churn', 'Churn % by plan category',
                           ORANGE, '.1f', order=['Basic', 'Standard', 'Premium', 'Ultra']),
                       width='stretch')
st.altair_chart(bar(churn_by('ContractType'), 'ContractType', 'Churn', 'Churn % by contract type', ORANGE, '.1f'),
                width='stretch')
st.caption('Revenue is the amount billed, not cash received. Active users includes customers who left '
           'during the last month. Churn over a longer date range is naturally higher.')
