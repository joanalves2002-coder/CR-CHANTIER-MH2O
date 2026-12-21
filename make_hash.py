"""Génère l'empreinte d'un mot de passe pour les secrets Streamlit.

Utilisation :  python make_hash.py
"""
import getpass

from auth import creer_empreinte

email = input("Adresse mail : ").strip().lower()
mdp = getpass.getpass("Mot de passe : ")
print("\nÀ coller dans les secrets Streamlit, section [users] :\n")
print(f'"{email}" = "{creer_empreinte(mdp)}"')
