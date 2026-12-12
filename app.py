# -*- coding: utf-8 -*-
"""
app.py - Point d'entrée de l'interface.   Lancer :  streamlit run app.py
"""
import streamlit as st

st.set_page_config(page_title="RecrutIA · Recrutement intelligent", page_icon="🔷", layout="wide",
                   initial_sidebar_state="expanded")

from ui import theme  # noqa: E402

st.logo("assets/logo.svg", icon_image="assets/icone.svg")

pages = [
    st.Page("views/accueil.py", title="Tableau de bord", icon=":material/dashboard:", default=True),
    st.Page("views/matching.py", title="Matching", icon=":material/target:"),
    st.Page("views/reseau.py", title="Réseau", icon=":material/hub:"),
    st.Page("views/explorer.py", title="Explorer", icon=":material/search:"),
    st.Page("views/publier.py", title="Publier", icon=":material/add_circle:"),
    st.Page("views/architecture.py", title="Architecture", icon=":material/speed:"),
]
navigation = st.navigation(pages)
theme.installer()
theme.barre_laterale()
navigation.run()
