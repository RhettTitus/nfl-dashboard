tab_names = [s for s in excel_data.sheet_names if s != "How To Use"]
if not tab_names:
    st.info("No sheets found in this workbook.")
    st.stop()
tabs = st.tabs(tab_names)

for i, sheet_name in enumerate(tab_names):
    with tabs[i]:
        df = pd.read_excel(excel_data, sheet_name=sheet_name)
        if df.empty:
            st.info("No data in this sheet.")
            continue

        tf1, tf2, tf3, tf4, tf5 = st.columns([1, 1, 1, 1, 2])
        with tf1:
            t_list = ["All Teams"] + sorted(df["Team"].dropna().astype(str).unique().tolist()) if "Team" in df.columns else ["All Teams"]
            f_team = st.selectbox(f"Team ({sheet_name}):", t_list, key=f"t_{sheet_name}")
        with tf2:
            pos_col = next((c for c in ["Pos", "Position"] if c in df.columns), None)
            p_list = ["All Positions", "QB", "RB", "WR", "TE"] if pos_col else ["All Positions"]
            f_pos = st.selectbox(f"Pos ({sheet_name}):", p_list, key=f"p_{sheet_name}")
        with tf3:
            side_list = ["All Sides", "Over", "Under"] if "Side" in df.columns else ["All Sides"]
            f_side = st.selectbox(f"Side ({sheet_name}):", side_list, key=f"s_{sheet_name}")
        with tf4:
            act_col = "Action" if "Action" in df.columns else None
            act_list = ["All Actions", "MAX BET", "ANCHOR", "STRONG BET"] if act_col else ["All Actions"]
            f_act = st.selectbox(f"Action ({sheet_name}):", act_list, key=f"a_{sheet_name}")
        with tf5:
            f_search = st.text_input(f"🔍 Search ({sheet_name}):", "", key=f"sr_{sheet_name}")

        if f_team != "All Teams" and "Team" in df.columns:
            df = df[df["Team"].astype(str) == f_team]
        if f_pos != "All Positions" and pos_col:
            df = df[df[pos_col].astype(str).str.contains(f_pos, case=False, na=False)]
        if f_side != "All Sides" and "Side" in df.columns:
            df = df[df["Side"].astype(str) == f_side]
        if f_act != "All Actions" and act_col:
            df = df[df["Action"].astype(str).str.contains(f_act, case=False, na=False)]
        if f_search:
            mask = df.astype(str).apply(lambda row: row.str.contains(f_search, case=False).any(), axis=1)
            df = df[mask]

        for col in df.columns:
            if "EV" in col or "Market EV" in col:
                df[col] = df[col].apply(lambda x: format_percentage(x, is_ev=True))
            elif any(w in col for w in ["Prob", "Probability", "Win Prob"]):
                df[col] = df[col].apply(lambda x: format_percentage(x, is_ev=False))
            elif any(w in col for w in ["Line", "Projection", "Calibrated Proj"]):
                df[col] = df[col].apply(format_clean_decimal)
            elif col == "Odds":
                df[col] = df[col].apply(format_american_odds)

        df = df.drop(columns=[c for c in ["GameSortKey", "SortScore", "CleanName", "_pk", "_ev_val"] if c in df.columns], errors='ignore')

        st.dataframe(df, use_container_width=True, height=380)
