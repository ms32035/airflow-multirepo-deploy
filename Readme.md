# Airflow Multirepo Deploy plugin

Airflow plugin for deploying DAGs from multiple Git repository from Airflow webserver.

The plugin scans every folder in Airflow DAGs folder (without subfolders),
and check if it's a git repository. It's intended to be used in a scenario where DAGs are
stored in a single shared volume. The volume must be mounted in the webserver too.

It's been designed for scenarios where Airflow is deployed in a Kubernetes cluster,
and multiple teams deploy their DAGs from separate repos.

## Features

* Deploy DAGs from multiple Git repos
* See deployed commit for each environment
* Easily switch between branches

![](images/repos.png)
![](images/deployment.png)

## Installation

Requires Airflow 3.4+ and Python 3.11+.

```
pip install apache-airflow-multirepo-deploy
```

## Usage

### Airflow helm chart

To use this plugin with the official Airflow helm chart, you need to configure:
* `dags.persistence` to create a shared persistent volume
* `webserver.extraVolumes` and `webserver.extraVolumeMounts` to mount the volume in the webserver

### Configuration
Have a look at this configuration snippet and adjust it to your needs.
The only required part is the GitHub App configuration if you want to use GitHub App authentication.
If you don't configure it, the plugin will fall back to using SSH keys for authentication, which is also supported out of the box.

```
[multirepo_deploy]
# URL prefix for the deployment routes
url_prefix = deployment

# Path to the React app dist folder
react_app_dir = /path/to/plugin/ui/dist

# Optional post-deployment hook (Python callable)
# post_hook = mymodule.my_function

# Optional: restrict which branches can be deployed (comma-separated)
# allowed_branches = origin/main,origin/develop,origin/staging

# GitHub App Configuration (required for GitHub App authentication)
# To use GitHub App authentication, you need all three of these:

# 1. Your GitHub App ID (found in app settings)
gh_app_id = 123456

# 2. Base64-encoded private key for your GitHub App (PEM format)
#    Generate this from your GitHub App settings
gh_app_private_key = LS0tLS1CRUdJTiBSU0EgUFJJVkFURSBLRVktLS0tLQo... (truncated for security)

# 3. Installation ID for your organization
#    Find this in the URL when you view the app installation:
#    https://github.com/organizations/YOUR_ORG/settings/installations/INSTALLATION_ID
gh_app_installation_id = 12345678

# Note: If these are not configured, only SSH key method will be available
```

### Authentication
While you should configure the Git authentication specific to your environment,
the plugin supports multiple SSH keys (like GitHub deployment keys) out of the box.
For a given repo , simply store the SSH key in a file `<repo_folder_name>.key`
in the parent folder of the repo.

## Development

### Python tests

Requires [uv](https://docs.astral.sh/uv/) and git. From the repository root:

```bash
uv venv --python 3.13
source .venv/bin/activate
uv pip install -r pyproject.toml --group test
python -m pytest
```

This installs only the dependencies. Installing the package itself would also build the UI.
Later runs need just the `source` and `python -m pytest` lines.

### UI tests

Requires Node.js 22.12+ and [pnpm](https://pnpm.io/).

```bash
cd src/airflow_multirepo_deploy/ui
pnpm install
pnpm test
pnpm lint
```
