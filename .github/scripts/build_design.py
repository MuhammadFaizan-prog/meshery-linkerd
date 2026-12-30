"""Build the Meshery design that the E2E workflow deploys.

Reads rendered Kubernetes resources as JSON lines on stdin and writes a
designs.meshery.io/v1beta3 design to stdout. Each resource becomes a
component of the kubernetes model, so the server can find its definition
in the registry by kind and apiVersion.
"""

import json
import sys
from uuid import NAMESPACE_URL, uuid5

CLUSTER_SCOPED_KINDS = {
    "Namespace",
    "ClusterRole",
    "ClusterRoleBinding",
    "CustomResourceDefinition",
    "MutatingWebhookConfiguration",
    "ValidatingWebhookConfiguration",
}


def build_design(name, resources):
    design_id = uuid5(NAMESPACE_URL, f"meshery-linkerd/{name}")
    resources = list(resources)
    namespaces = {
        r["metadata"]["name"] for r in resources if r["kind"] == "Namespace"
    }
    components = []
    for resource in resources:
        kind = resource["kind"]
        metadata = resource["metadata"]
        namespace = metadata.get("namespace", "")
        display_name = metadata["name"]
        components.append(
            {
                "id": str(uuid5(design_id, f"{kind}/{namespace}/{display_name}")),
                "displayName": display_name,
                "component": {"kind": kind, "version": resource["apiVersion"]},
                "modelReference": {"name": "kubernetes"},
                "metadata": {
                    "isNamespaced": kind not in CLUSTER_SCOPED_KINDS,
                    "dependsOn": [namespace] if namespace in namespaces else [],
                },
                "configuration": {
                    key: value
                    for key, value in resource.items()
                    if key not in ("apiVersion", "kind", "status")
                },
            }
        )
    return {
        "id": str(design_id),
        "name": name,
        "version": "1.0.0",
        "schemaVersion": "designs.meshery.io/v1beta3",
        "components": components,
        "relationships": [],
    }


if __name__ == "__main__":
    design = build_design(sys.argv[1], (json.loads(line) for line in sys.stdin))
    workloads = {
        c["displayName"]
        for c in design["components"]
        if c["component"]["kind"] in ("DaemonSet", "Deployment")
    }
    missing = set(sys.argv[2].split()) - workloads
    if missing:
        sys.exit(f"Missing workloads in {sys.argv[1]}: {sorted(missing)}")
    json.dump(design, sys.stdout)
