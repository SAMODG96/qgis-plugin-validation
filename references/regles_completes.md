# Règles du dépôt officiel des extensions QGIS

Ces règles sont tirées des pages officielles, lues le 8 décembre 2026 (site plugins.qgis.org en version 4.6.0) :
- https://docs.qgis.org/latest/en/docs/pyqgis_developer_cookbook/plugins/plugins.html (métadonnées) ;
- https://plugins.qgis.org/docs/publish (exigences de publication) ;
- https://plugins.qgis.org/docs/approval (règles des modérateurs) ;
- https://plugins.qgis.org/docs/security-scanning et ses sous-pages tools, rules, skipping, config-files, troubleshooting ;
- https://plugins.qgis.org/docs/migrate-qgis4 ;
- https://plugins.qgis.org/docs/faq.

Les règles changent : en cas de doute, relis la page concernée.

---

## 1. Structure du ZIP

| Règle | Niveau |
|---|---|
| Un seul dossier à la racine du ZIP : le dossier du plugin (son « package_name »). | Obligatoire |
| Nom du dossier : lettres ASCII, chiffres, `_` et `-` seulement, sans chiffre au début. | Obligatoire |
| `metadata.txt`, `__init__.py` et `LICENSE` dans ce dossier. | Obligatoire |
| `__init__.py` définit `classFactory(iface)`, qui renvoie l'objet du plugin. | Obligatoire |
| 25 Mo au plus. | Obligatoire |
| Pas de binaires. | Obligatoire (un plugin qui utilise des binaires n'est pas approuvé) |
| README et icône présents. | Recommandé |
| Ni `__MACOSX`, ni `.git`, ni `__pycache__`, ni autre dossier caché. | Recommandé |
| Pas de fichiers générés : `ui_*.py`, `resources_rc.py`, aide générée. | Recommandé |
| Le nom du plugin et du dossier ne répètent pas le mot « plugin ». | Recommandé |
| Le ZIP déposé est identique au code du dépôt indiqué dans `repository`. | Recommandé, vérifié par les modérateurs |

Le nom du dossier ne peut plus être changé après la première publication : QGIS considérerait l'ancien plugin comme désinstallé (FAQ). Le nom affiché ne se change que par l'équipe d'administration, sur demande écrite depuis l'adresse de l'auteur.

## 2. metadata.txt

Fichier INI encodé en UTF-8, section `[general]`. Pas de HTML dans les textes.

### Champs obligatoires

| Champ | Contenu |
|---|---|
| `name` | Nom court du plugin. |
| `qgisMinimumVersion` | Version minimale de QGIS, en notation pointée (`3.22`). |
| `description` | Texte court, sans HTML. Le dépôt exige une description courte **en anglais**. |
| `about` | Texte détaillé, sans HTML. Indique les dépendances externes et les restrictions. |
| `version` | Version en notation pointée. Unique pour chaque dépôt. |
| `author` | Nom de l'auteur. |
| `email` | Adresse de l'auteur : affichée aux utilisateurs connectés et dans le gestionnaire d'extensions. |
| `repository` | URL valide du dépôt de code source. |

### Champs facultatifs

| Champ | Contenu |
|---|---|
| `qgisMaximumVersion` | Vide : fixé à « version majeure de qgisMinimumVersion + .99 » au dépôt. `4.99` pour QGIS 4. |
| `changelog` | Texte sur plusieurs lignes, sans HTML. Les modérateurs l'attendent à chaque nouvelle version. |
| `experimental` | `True` ou `False`, pour cette version seulement. |
| `deprecated` | `True` ou `False`, pour tout le plugin. |
| `tags` | Liste séparée par des virgules (espaces permis dans un mot-clé). En anglais ; réutiliser les mots-clés existants. |
| `homepage` | URL valide d'une page qui décrit le plugin. Obligatoire en pratique (voir §3). |
| `tracker` | URL valide pour signaler les problèmes. Obligatoire en pratique (voir §3). |
| `icon` | Nom ou chemin relatif d'une image « web » : **PNG ou JPEG**. |
| `category` | `Raster`, `Vector`, `Database`, `Mesh` ou `Web` (la documentation omet parfois `Mesh`). À omettre si le plugin est dans le menu Extensions. |
| `plugin_dependencies` | Liste à la pip, séparée par des virgules, avec le champ `name` des autres plugins : `MonAutrePlugin==1.12,EncoreUn`. Depuis QGIS 3.8. |
| `server` | `True` ou `False` : plugin pour QGIS Server. |
| `hasProcessingProvider` | `True` ou `False` : le plugin fournit des algorithmes Processing. |

`supportsQt6` n'existe plus (voir §7) : supprime la ligne.

### Version

Le dépôt choisit la « dernière » version par comparaison de chaînes du numéro, pas par date de dépôt. Utilise MAJOR.MINOR.PATCH et augmente toujours le numéro. Un numéro déjà déposé ne peut pas l'être une seconde fois.

## 3. Exigences de publication et règles des modérateurs

### Exigences (page publish)

- Au moins une documentation minimale.
- Liens valides vers la page d'accueil (`homepage`), le dépôt de code (`repository`, public, sans fichiers zippés), la page des problèmes (`tracker`), et une licence.
- Une description courte en anglais.
- Licence compatible avec la GPL v2 ou plus. Respecter les licences des bibliothèques et ressources embarquées.
- Dépendances externes indiquées dans `about`.
- Pas de binaires.
- 25 Mo au plus.

### Conseils (page publish)

- Pas de fichiers générés dans le dépôt.
- Ni `__MACOSX`, ni `.git`, ni `__pycache__`, ni dossiers cachés.
- README et LICENSE présents.
- Pas le mot « plugin » dans le nom ni dans le dossier.
- Code du ZIP identique au dépôt de code.
- `QgsNetworkAccessManager` plutôt que urllib2 ou requests.
- Commentaires en anglais. Exigences et restrictions dans la description.
- Fonctionner sous Windows, Linux et macOS.

### Règles de validation d'un nouveau plugin (page approval)

- **Homepage** : doit mener à une page qui décrit le fonctionnement du plugin. À défaut, le README ou le dépôt de code. Tout autre lien entraîne un refus.
- **Tracker** : la page des problèmes (issues) du dépôt de code.
- **Code repository** : accessible, public, et pas un fichier zippé. Les plugins qui utilisent des binaires ne sont pas approuvés.
- Des essais au hasard vérifient que le plugin s'installe et tourne sans faire planter QGIS. Il doit être multiplateforme (Unix et Windows).

### Nouvelles versions d'un plugin publié

- Un `changelog` et un numéro de version augmenté.
- Les liens homepage, tracker et repository sont revérifiés.
- Les utilisateurs « de confiance » sont approuvés automatiquement si l'analyse passe ; les autres attendent un membre de l'équipe.

### Déroulement d'un dépôt

1. Validation de structure (métadonnées, format du paquet, taille).
2. Courriel de confirmation, puis courriel des résultats de l'analyse.
3. États d'une version :
   - **Validating** : en file ou en cours d'analyse, non téléchargeable ;
   - **Validated** : aucun problème critique, prête pour l'approbation ;
   - **Validated (configured)** : idem, avec un fichier de configuration d'analyse dans le ZIP ;
   - **Blocked** : problème critique, ni téléchargeable ni approuvable.
4. Résultats complets dans l'onglet **Security** de la version.

## 4. Analyse de sécurité

### Outils

| Outil | Bloque ? | Ce qu'il cherche |
|---|---|---|
| Bandit | **Oui** (règles critiques) | Analyse statique du Python : subprocess avec shell=True, eval/exec/pickle, injection SQL, mots de passe écrits dans le code, cryptographie faible… |
| detect-secrets | **Oui** (règles critiques) | Identifiants AWS et cloud, clés d'API, jetons OAuth, clés SSH privées, chaînes de connexion à une base, chaînes à forte entropie. |
| Flake8 | Informatif, sauf quelques codes critiques | Style PEP 8, erreurs de syntaxe, noms non définis, imports et variables inutilisés. |
| Analyse des fichiers | Informatif, sauf fichier suspect | Fichiers exécutables ou cachés, types suspects (binaires compilés, scripts), permissions inhabituelles. |

Les pages se contredisent : la vue d'ensemble dit que flake8 et l'analyse des fichiers ne bloquent jamais, la page des règles classe quelques-uns de leurs codes en critique. Prudence : traite ces codes comme bloquants.

Contrôle local, avant dépôt :
```
pip install bandit detect-secrets flake8
bandit -r dossier_du_plugin/
detect-secrets scan dossier_du_plugin/
flake8 dossier_du_plugin/
```

Une nouvelle analyse manuelle rafraîchit les résultats mais ne change pas l'état. Une version « Blocked » ne peut pas être débloquée : corrige et dépose une nouvelle version.

### Règles et sévérités

205 règles au total (127 actives) : 68 critiques, 61 avertissements, 76 informations. Une règle critique bloque.

**Bandit — critiques (bloquantes)** : B102 (exec), B103 (chmod trop permissif), B105, B106, B107 (mots de passe écrits dans le code), B111, B201, B202, B301 (pickle), B302 (marshal), B304, B305 (chiffrement faible), B306 (mktemp), B307 (eval), B312 (telnetlib), B321 (ftplib), B323, B401 (telnet), B402 (ftplib), B412, B413, B501, B502, B503 (TLS non vérifié ou obsolète), B505 (clé faible), B506 (yaml.load), B507 (SSH sans vérification d'hôte), B601, B602 (shell=True), B604, B605 (os.system), B609, B610, B611, B612, B613, B615, B701 (jinja2 sans échappement).

**Bandit — avertissements** : B101 (assert), B104, B108 (dossier temporaire en dur), B110 (try/except/pass), B112 (try/except/continue), B113 (requête sans délai), B303, B308, B310 (urlopen), B311 (random), B313, B314, B315, B316, B317, B318, B319, B320 (analyse XML sans defusedxml), B324 (hachage faible), B403 (pickle), B405, B406, B407, B408, B409 (imports XML), B504, B508, B509, B603, B606, B607 (subprocess), B608 (SQL construit par chaîne), B614, B702, B703, B704.

**Bandit — informations** : B109, B404 (import subprocess), B410, B411.

**detect-secrets — critiques** : AWSKeyDetector, ArtifactoryDetector, AzureStorageKeyDetector, BasicAuthDetector, CloudantDetector, DiscordBotTokenDetector, GitHubTokenDetector, GitLabTokenDetector, IbmCloudIamDetector, IbmCosHmacDetector, JwtTokenDetector, MailchimpDetector, NpmDetector, OpenAIDetector, PrivateKeyDetector, PypiTokenDetector, SendGridDetector, SlackDetector, SoftlayerDetector, SquareOAuthDetector, StripeDetector, TelegramBotTokenDetector, TwilioKeyDetector.

**detect-secrets — avertissements** : Base64HighEntropyString, HexHighEntropyString, KeywordDetector. **Information** : IPPublicDetector.

**Flake8 — critiques** : E901, E902, E999 (erreur de syntaxe), F821 (nom non défini), F823, F831.

**Flake8 — avertissements** : C901 (complexité, seuil 10), E101, E711, E712, E713, E714, E721, E722 (except nu), E731, E741, E742, E743, F402, F403, F404, F405, F811, F822, F901, W605.

**Flake8 — informations** : environ 70 codes de style, dont E501 (longueur de ligne, 79 par défaut), F401 (import inutilisé) et F841 (variable inutilisée).

**Analyse des fichiers** (cette partie de la page n'a été lue qu'en résumé) :
- FILE_SUSPICIOUS (critique) : extension suspecte, par exemple .exe, .dll, .so, .sh, .bat, .cmd ;
- FILE_BINARY (avertissement) : fichier binaire ;
- FILE_EXECUTABLE (avertissement) : bit d'exécution positionné ;
- FILE_HIDDEN (information) : fichier dont le nom commence par un point.

### Ignorer une règle

- Seules les règles actives **et** marquées « skippable » peuvent être ignorées. Par défaut, les règles critiques ne le sont pas ; les avertissements et informations le sont, et les informations sont désactivées.
- **Formulaire web** : un panneau « Security Rules » apparaît sous le champ du fichier quand des règles peuvent être ignorées. Désactive une règle pour l'ignorer, pour ce dépôt seulement.
- **API REST** : en-tête `Authorization: Token …`, POST sur `https://plugins.qgis.org/plugins/<plugin-slug>/version/add/`, un champ `skip_security_rules` par code (sensible à la casse : `B311`, `KeywordDetector`, `E722`). Les codes inconnus ou non ignorables sont ignorés sans message.
- **XML-RPC** : toutes les règles ignorables sont ignorées automatiquement.
- Chaque contournement est journalisé et visible dans l'onglet Security et par les administrateurs.
- Les pages ne parlent pas des commentaires `# nosec` ni `# noqa` : ne compte pas dessus, utilise plutôt un fichier `.bandit`.

### Fichiers de configuration

Trois fichiers seulement sont reconnus, **dans le dossier du plugin, à côté de metadata.txt** (pas dans un sous-dossier). Certains outils de paquet suppriment les fichiers qui commencent par un point : vérifie qu'ils sont bien dans le ZIP. Ils donnent l'état « Validated (configured) », ne lèvent jamais un blocage critique, et la politique pourra limiter ce qu'ils suppriment.

`.bandit` :
```
[bandit]
skips = B405,B314
exclude = vendor,tests/fixtures
```

`.secrets.baseline` : `detect-secrets scan dossier_du_plugin/ > .secrets.baseline`, relire, puis l'inclure. Les constats déjà dans la base sont acceptés ; les nouveaux sont signalés.

`.flake8` :
```
[flake8]
extend-ignore = E501
per-file-ignores =
    vendor/*.py: E501,F401,F811
```

### Faux positif

1. Ignorer la règle au dépôt si elle est ignorable.
2. Ou ajouter un fichier de configuration.
3. Ou ouvrir un ticket pour une règle obligatoire : https://github.com/qgis/QGIS-Plugins-Website/issues/new?template=security_check.yml (cela ne débloque pas la version).

L'analyse tourne sur le serveur du dépôt ; le code n'est pas envoyé à un service extérieur.

## 5. Compatibilité QGIS 4

- Liste « QGIS 4 Ready » : `qgisMaximumVersion=4.99` (ou plus) dans metadata.txt.
- Une version est listée pour QGIS 4 si `qgisMinimumVersion` ≥ 4.0 ou `qgisMaximumVersion` ≥ 4.0 :
  - min 3.22, max 4.99 : listée pour 3.22 et plus, et pour 4.x ;
  - min 4.0, max 4.99 : listée pour 4.x seulement ;
  - min 3.22, max 3.99 : non listée pour QGIS 4.
- Sans `qgisMaximumVersion`, la compatibilité court jusqu'à la fin de la version majeure de `qgisMinimumVersion`.
- `supportsQt6` était un drapeau temporaire. Il a été retiré du cœur de QGIS et n'a plus aucun effet ; les plugins qui ne comptaient que sur lui ont été retirés de la liste. **Supprime la ligne.**
- Code : remplacer les API propres à Qt5 et les imports `PyQt5` par `qgis.PyQt`. Voir la page du wiki QGIS « Plugin migration to be compatible with Qt5 and Qt6 ». En pratique :
  - énumérations qualifiées : `Qt.AlignmentFlag.AlignLeft` et non `Qt.AlignLeft`, `QMessageBox.StandardButton.Yes` ;
  - `exec()` plutôt que `exec_()`, qui n'existe plus en PyQt6 (garder un repli si QGIS 3 doit rester pris en charge) ;
  - `QAction` vient de `QtGui` en Qt6 ; `qgis.PyQt.QtWidgets` le fournit encore pour les deux versions.
- Au dépôt, l'outil pyqgis4-checker s'exécute ; ses résultats sont dans l'onglet « Qt6 Check ». Il est informatif et ne bloque pas.
- Teste sur une version de QGIS 4 (finale ou nocturne).

## 6. Questions fréquentes (FAQ)

- Renommer le nom affiché : par l'interface d'administration seulement, sur demande écrite de l'auteur à l'équipe d'administration des plugins.
- Renommer le dossier (package_name) : n'est plus possible. Garder l'identifiant d'origine.
- Numéros de version : comparaison de chaînes ; utiliser MAJOR.MINOR.PATCH.
