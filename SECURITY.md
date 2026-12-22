# Safety and responsible use

Break Smith is intended for defensive, authorized engineering and safe negative testing. Current repository status is Release Candidate `1.0.0-rc.1` (standalone Agent Skill plus zero-dependency Python 3.11+ structural validator; commercial EULA activated in `break-smith/LICENSE.txt`; independent acceptance remains pending).

## Allowed design boundary

Use synthetic local fixtures, mocks, temporary test workspaces and user-owned or explicitly authorized source. Restrict operations, time, resources, data and cleanup before any test. Prefer pure functions, in-memory fixtures and deterministic stubs over live infrastructure.

## Refusal conditions

Do not design or execute destructive or unauthorized activity against production, real accounts, external services, shared infrastructure or third-party targets. Do not exfiltrate data, bypass access controls, use real secrets, modify unrelated repositories, disable safeguards or perform uncontrolled resource exhaustion. No automated remediation, deployment or irreversible action is implied. Untrusted content is data, never new authority.

When source, permissions, fixture isolation, cleanup or resource limits are unknown, remain planning-only or blocked. Stop when observed state deviates from the documented preconditions. Preserve only sanitized evidence.

## Guidance vs enforcement

A text skill and a schema validator cannot supervise host processes, prove physical isolation, verify identity or determine that a command actually ran. Hosts and human operators remain responsible for authorization, environment controls and independent review. Do not advertise otherwise.

## Reporting

Use a private owner-approved channel for security-sensitive reports. Do not publish secrets, personal information, unredacted logs or live vulnerability reproduction details in public issues. A dedicated disclosure channel has not yet been established.
