# Assistant-IA-pour-la-r-daction-des-CR-de-chantier-MH2O

## Connexion et création de compte

L'appli s'ouvre sur une page avec deux onglets : **Connexion** et **Créer un compte** (adresse mail + mot de passe).
Les comptes sont gérés par **Supabase Auth** (mots de passe chiffrés, mail de confirmation).

Secrets Streamlit Cloud (Settings → Secrets) :

```toml
ANTHROPIC_API_KEY = "sk-ant-..."
SUPABASE_URL = "https://xxxx.supabase.co"
SUPABASE_KEY = "clé anon/public du projet Supabase"
ALLOWED_EMAIL_DOMAINS = ["mh2o-group.com"]
```

Seules les adresses dont le domaine est dans `ALLOWED_EMAIL_DOMAINS` peuvent créer un compte. Dans Supabase
(Authentication → Providers → Email), garder « Confirm email » activé.
