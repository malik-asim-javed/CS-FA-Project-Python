import streamlit as st
import sqlite3
import pandas as pd
from datetime import date

def show_traditional_ledger(conn):
    st.header("General Ledger (T-Accounts)")
    existing_accounts = pd.read_sql_query("SELECT DISTINCT account FROM journal_lines", conn)
    
    if existing_accounts.empty:
        st.info("No transactions found yet. Go to the Journal page to add some!")
        return

    selected_account = st.selectbox("Select Account", existing_accounts['account'].tolist())

    
    query = f"""
        SELECT e.entry_date as Date, e.description as Description, l.debit, l.credit
        FROM journal_lines l
        JOIN journal_entries e ON l.entry_id = e.id
        WHERE l.account = ?
        ORDER BY e.id ASC
    """
    df = pd.read_sql_query(query, conn, params=(selected_account,))

    
    debits = df[df['debit'] > 0][['Date', 'Description', 'debit']].rename(columns={'debit': 'Amount'})
    credits = df[df['credit'] > 0][['Date', 'Description', 'credit']].rename(columns={'credit': 'Amount'})

    total_dr = debits['Amount'].sum()
    total_cr = credits['Amount'].sum()
    balance = abs(total_dr - total_cr)

    
    if total_dr > total_cr:
        new_row = pd.DataFrame({'Date': ['-'], 'Description': ['Balance c/d'], 'Amount': [balance]})
        credits = pd.concat([credits, new_row], ignore_index=True)
    elif total_cr > total_dr:
        new_row = pd.DataFrame({'Date': ['-'], 'Description': ['Balance c/d'], 'Amount': [balance]})
        debits = pd.concat([debits, new_row], ignore_index=True)

    
    max_rows = max(len(debits), len(credits))
    
    def pad_dataframe(df, target_rows):
        current_rows = len(df)
        if current_rows < target_rows:
            
            padding = pd.DataFrame([{col: "" for col in df.columns} for _ in range(target_rows - current_rows)])
            return pd.concat([df, padding], ignore_index=True)
        return df

    debits_padded = pad_dataframe(debits, max_rows)
    credits_padded = pad_dataframe(credits, max_rows)

    
    st.subheader(f"Account: {selected_account}")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("<h4 style='text-align: center; border-bottom: 2px solid black;'>Debit (Dr)</h4>", unsafe_allow_html=True)
        
        st.table(debits_padded)
        st.markdown(f"**Total: {max(total_dr, total_cr):,.2f}**")

    with col2:
        st.markdown("<h4 style='text-align: center; border-bottom: 2px solid black;'>Credit (Cr)</h4>", unsafe_allow_html=True)
        st.table(credits_padded)
        st.markdown(f"**Total: {max(total_dr, total_cr):,.2f}**")

    
    if total_dr != total_cr:
        side = "Debit" if total_dr > total_cr else "Credit"
        st.write(f"---")
        st.markdown(f"**Balance b/d:** {balance:,.2f} ({side} side)")


def init_db():
    conn = sqlite3.connect('accounting.db', check_same_thread=False)
    c = conn.cursor()
    
    c.execute('''CREATE TABLE IF NOT EXISTS journal_entries 
                 (id INTEGER PRIMARY KEY, entry_date TEXT, description TEXT, currency TEXT)''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS journal_lines 
                 (id INTEGER PRIMARY KEY, entry_id INTEGER, account TEXT, debit REAL, credit REAL,
                 FOREIGN KEY(entry_id) REFERENCES journal_entries(id))''')
    conn.commit()
    return conn

def show_trial_balance(conn):
    st.header("Trial Balance")

    
    query = "SELECT account, debit, credit FROM journal_lines"
    df = pd.read_sql_query(query, conn)

    if df.empty:
        st.warning("No data available to generate a Trial Balance.")
        return

    summary = df.groupby('account').sum().reset_index()

    trial_data = []
    total_dr_col = 0
    total_cr_col = 0

    for index, row in summary.iterrows():
        net_balance = row['debit'] - row['credit']
        
        if net_balance > 0:
            
            trial_data.append({'Account': row['account'], 'Debit': net_balance, 'Credit': 0})
            total_dr_col += net_balance
        elif net_balance < 0:
            
            trial_data.append({'Account': row['account'], 'Debit': 0, 'Credit': abs(net_balance)})
            total_cr_col += abs(net_balance)
        else:
            
            trial_data.append({'Account': row['account'], 'Debit': 0, 'Credit': 0})


    tb_df = pd.DataFrame(trial_data)


    st.table(tb_df)

    col1, col2 = st.columns(2)
    col1.metric("Total Debits", f"{total_dr_col:,.2f}")
    col2.metric("Total Credits", f"{total_cr_col:,.2f}")

    if round(total_dr_col, 2) == round(total_cr_col, 2):
        st.success("Trial Balance is Balanced!")
    else:
        st.error("Trial Balance is Out of Balance! Check your journal entries.")

def show_income_statement(conn, account_categories):
    st.header("Income Statement")
    

    query = "SELECT account, SUM(debit) - SUM(credit) as net_balance FROM journal_lines GROUP BY account"
    df = pd.read_sql_query(query, conn)
    

    df['Category'] = df['account'].map(account_categories)
    
    revenues = df[df['Category'] == 'Revenue']
    expenses = df[df['Category'] == 'Expense']
    
    
    total_revenue = abs(revenues['net_balance'].sum())
    
    total_expense = expenses['net_balance'].sum()
    
    net_income = total_revenue - total_expense
    
    # display
    st.subheader("Revenue")
    st.table(revenues[['account', 'net_balance']].rename(columns={'net_balance': 'Amount'}))
    
    st.subheader("Expenses")
    st.table(expenses[['account', 'net_balance']].rename(columns={'net_balance': 'Amount'}))
    
    st.metric("Net Income (Profit/Loss)", f"{net_income:,.2f}")
    return net_income

def show_balance_sheet(conn, account_categories, net_income):
    st.header("Balance Sheet")
    
    query = "SELECT account, SUM(debit) - SUM(credit) as net_balance FROM journal_lines GROUP BY account"
    df = pd.read_sql_query(query, conn)
    df['Category'] = df['account'].map(account_categories)
    
    assets = df[df['Category'] == 'Asset']
    liabilities = df[df['Category'] == 'Liability']
    equity = df[df['Category'] == 'Equity']
    
    total_assets = assets['net_balance'].sum()
    total_liabilities = abs(liabilities['net_balance'].sum())
    total_equity = abs(equity['net_balance'].sum()) + net_income
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("Assets")
        st.table(assets)
        st.write(f"**Total Assets: {total_assets:,.2f}**")
        
    with col2:
        st.subheader("Liabilities & Equity")
        st.table(liabilities)
        st.write(f"Equity (including Net Income): {total_equity:,.2f}")
        st.write(f"**Total L + E: {total_liabilities + total_equity:,.2f}**")
        
    if round(total_assets, 2) == round(total_liabilities + total_equity, 2):
        st.success("The Balance Sheet is perfectly balanced!")

conn = init_db()


st.title("Accounting System with SQLite")


accounts_list = ["Cash","Capital","Purchase Account","Inventory", "Accounts Payable", "Owner's Equity", "Sales Revenue", "Rent Expense"]
account_categories = {
    "Cash": "Asset",
    "Inventory": "Asset",
    "Capital": "Equity",
    "Purchase Account": "Expense",
    "Accounts Payable": "Liability",
    "Owner's Equity": "Equity",
    "Sales Revenue": "Revenue",
    "Rent Expense": "Expense"
}

currency = st.selectbox("Select Currency", ["PKR", "USD"])


with st.form("journal_form", clear_on_submit=True):
    st.subheader("New Journal Entry")
    
    col_date, col_desc = st.columns([1, 2])
    entry_date = col_date.date_input("Date", date.today())
    description = col_desc.text_input("Description")

    st.divider()
    
    
    col1, col2, col3 = st.columns(3)
    dr_acc = col1.selectbox("Debit Account", accounts_list)
    dr_amt = col2.number_input("Debit Amount", min_value=0)
    
    st.write("---")
    
    col4, col5, col6 = st.columns(3)
    cr_acc = col4.selectbox("Credit Account", accounts_list)
    cr_amt = col5.number_input("Credit Amount", min_value=0)

    submit = st.form_submit_button("Post Transaction")


if submit:
    if dr_amt != cr_amt or dr_amt == 0:
        st.error("Transaction Unbalanced: Debits must equal Credits and be greater than 0.")
    else:
        cursor = conn.cursor()
        
        cursor.execute("INSERT INTO journal_entries (entry_date, description, currency) VALUES (?, ?, ?)", 
                       (str(entry_date), description, currency))
        entry_id = cursor.lastrowid
        
        
        cursor.execute("INSERT INTO journal_lines (entry_id, account, debit, credit) VALUES (?, ?, ?, ?)", 
                       (entry_id, dr_acc, dr_amt, 0.0))
        cursor.execute("INSERT INTO journal_lines (entry_id, account, debit, credit) VALUES (?, ?, ?, ?)", 
                       (entry_id, cr_acc, 0.0, cr_amt))
        
        conn.commit()
        st.success(f"Transaction #{entry_id} saved successfully!")

st.header("Recent Journal Entries")
query = '''
    SELECT e.entry_date, e.description, l.account, l.debit, l.credit, e.currency
    FROM journal_entries e
    JOIN journal_lines l ON e.id = l.entry_id
    ORDER BY e.id DESC
'''
df = pd.read_sql_query(query, conn)
st.dataframe(df, use_container_width=True)

# navigation
st.sidebar.title("Navigation")
page = st.sidebar.radio("Go to", ["Journal Entry", "General Ledger", "Trial Balance", "Financial Statements"])

if page == "Journal Entry":
    
    pass 

elif page == "General Ledger":
    show_traditional_ledger(conn)

elif page == "Trial Balance":
    show_trial_balance(conn)

elif page == "Financial Statements":
    st.header("Year-End Reports")
    
    net_inc = show_income_statement(conn, account_categories)
    st.divider()
    
    show_balance_sheet(conn, account_categories, net_inc)