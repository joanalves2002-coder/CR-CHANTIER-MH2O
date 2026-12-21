# Assistant-IA-pour-la-r-daction-des-CR-de-chantier-MH2O

## Connexion (adresse mail + mot de passe)

L'appli demande une adresse mail et un mot de passe. Les comptes sont dans les **secrets Streamlit**
(Streamlit Cloud → l'appli → Settings → Secrets), pas dans le code :

```toml
ANTHROPIC_API_KEY = "sk-ant-..."

[users]
"prenom.nom@mh2o.fr" = "pbkdf2$...$..."
```

Pour créer un compte : lancer `python make_hash.py`, saisir l'adresse et le mot de passe, puis coller la ligne
affichée dans la section `[users]`. Pour retirer un accès, supprimer la ligne. Après 5 essais ratés, la
connexion est bloquée 60 secondes.
