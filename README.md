# Addon Comments

**English** | [Français](#français)

Every hour, a GitHub Actions workflow reads the public CurseForge comments of every addon published by [Aipickk](https://www.curseforge.com/members/aipickk/projects), and the issues and comments of every public Aipickk repository on GitHub, and saves them here. New projects and repositories are picked up automatically as soon as they are public.

- `data/comments.json`: every CurseForge project with its comments.
- `data/github.json`: every GitHub repository with its latest issues and comments. It is updated when something changes, and at least once a day.
- `data/status.json`: time of the last check, comment and download counts per project. It is updated when something changes, and at least once a day.

To report a bug or suggest an idea, please use the GitHub issues of the addon itself.

---

## Français

Toutes les heures, un workflow GitHub Actions lit les commentaires CurseForge publics de chaque addon publié par [Aipickk](https://www.curseforge.com/members/aipickk/projects), ainsi que les fiches (issues) et commentaires de chaque dépôt GitHub public d'Aipickk, et les enregistre ici. Les nouveaux projets et dépôts sont ajoutés tout seuls dès qu'ils sont publics.

- `data/comments.json` : chaque projet CurseForge avec ses commentaires.
- `data/github.json` : chaque dépôt GitHub avec ses dernières fiches et ses derniers commentaires. Il est mis à jour quand quelque chose change, et au moins une fois par jour.
- `data/status.json` : heure de la dernière vérification, nombre de commentaires et de téléchargements par projet. Il est mis à jour quand quelque chose change, et au moins une fois par jour.

Pour signaler un bug ou proposer une idée, utilisez les issues GitHub de l'addon concerné.
