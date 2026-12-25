package release_manager

import rego.v1

deny contains "Trivy report is missing or invalid" if {
    not is_object(input.trivy)
}

deny contains msg if {
    results := object.get(input.trivy, "Results", [])
    results != null
    some result in results
    vulnerabilities := object.get(result, "Vulnerabilities", [])
    vulnerabilities != null
    some vulnerability in vulnerabilities
    vulnerability.Severity == "CRITICAL"
    id := object.get(vulnerability, "VulnerabilityID", "unknown CVE")
    msg := sprintf("Critical vulnerability blocks release: %s", [id])
}

deny contains "SBOM must be valid SPDX JSON" if {
    not is_object(input.sbom)
}

deny contains "SBOM is missing its SPDX version or document name" if {
    is_object(input.sbom)
    object.get(input.sbom, "spdxVersion", "") == ""
}

deny contains "SBOM is missing its SPDX version or document name" if {
    is_object(input.sbom)
    object.get(input.sbom, "name", "") == ""
}

deny contains "SBOM has no package inventory" if {
    is_object(input.sbom)
    packages := object.get(input.sbom, "packages", [])
    packages == null
}

deny contains "SBOM has no package inventory" if {
    is_object(input.sbom)
    packages := object.get(input.sbom, "packages", [])
    packages != null
    count(packages) == 0
}

deny contains "SBOM package is missing a name" if {
    is_object(input.sbom)
    packages := object.get(input.sbom, "packages", [])
    packages != null
    some pkg in packages
    object.get(pkg, "name", "") == ""
}
