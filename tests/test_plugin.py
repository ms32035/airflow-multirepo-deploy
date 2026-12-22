from airflow_multirepo_deploy import AirflowMultiRepoDeploymentPlugin, plugin


def test_registration():
    react_app = AirflowMultiRepoDeploymentPlugin.react_apps[0]
    fastapi_app = AirflowMultiRepoDeploymentPlugin.fastapi_apps[0]

    assert fastapi_app["app"] is plugin.app
    assert fastapi_app["url_prefix"] == "/deployment"
    assert react_app["bundle_url"] == "/deployment/multirepo-deploy-ui/main.umd.cjs"
    assert react_app["destination"] == "nav"
