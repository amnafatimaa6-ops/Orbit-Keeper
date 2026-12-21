            format_func=lambda p: str(p.relative_to(PROJECT_ROOT)),
        )
        content = selected_text.read_text(encoding="utf-8", errors="replace")
        st.text_area("File contents", content, height=350)


elif page == "Project Inventory":
    st.header("Complete project inventory")
    inventory = []
    for file in FILES:
        inventory.append({
            "Relative path": str(file.relative_to(PROJECT_ROOT)),
            "Category": classify_file(file),
            "Extension": file.suffix.lower(),
            "Size": format_bytes(file.stat().st_size),
        })

    inventory_df = pd.DataFrame(inventory)
    st.dataframe(inventory_df, use_container_width=True, height=550)
    st.download_button(
        "Download inventory CSV",
        data=inventory_df.to_csv(index=False).encode("utf-8"),
        file_name="orbit_keeper_file_inventory.csv",
        mime="text/csv",
    )

    st.subheader("Archive metadata")
    manifest_files = [p for p in FILES if p.name.upper() == "EXPORT_MANIFEST.JSON"]
    if manifest_files:
        st.json(read_json(manifest_files[0]))
    else:
        st.caption("No EXPORT_MANIFEST.json found. Inventory was generated from extracted files.")

st.sidebar.markdown("---")
st.sidebar.caption("ORBIT//KEEPER • Research dashboard")
st.sidebar.caption("Archived outputs are read-only. New TLE experiments are exported sep
