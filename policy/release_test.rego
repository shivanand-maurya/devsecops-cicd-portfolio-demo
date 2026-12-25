package release_manager

import rego.v1

test_valid_evidence_is_allowed if {
    count(deny) with input as {
        "trivy": {"Results": []},
        "sbom": {
            "spdxVersion": "SPDX-2.3",
            "name": "managed-app",
            "packages": [{"name": "Flask"}],
        },
    } == 0
}

test_critical_vulnerability_is_denied if {
    count(deny) with input as {
        "trivy": {
            "Results": [{
                "Vulnerabilities": [{
                    "Severity": "CRITICAL",
                    "VulnerabilityID": "CVE-DEMO-0001",
                }],
            }],
        },
        "sbom": {
            "spdxVersion": "SPDX-2.3",
            "name": "managed-app",
            "packages": [{"name": "Flask"}],
        },
    } == 1
}

test_missing_sbom_is_denied if {
    count(deny) with input as {"trivy": {"Results": []}} == 1
}
