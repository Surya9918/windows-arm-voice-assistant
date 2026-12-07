# Security Architecture & Safeguards

## 1. Threat Model & Security Boundaries

The assistant architecture treats the Large Language Model (LLM) as an **untrusted reasoning component**. Large language models can hallucinate, be influenced by prompt injections from untrusted web pages, or generate erroneous commands.

Therefore, the system architecture establishes the tool boundary as the hard security perimeter:

```
[Untrusted LLM Output]
          │
          ▼
┌─────────────────────────────────┐
│  Structured Schema Validation   │ (Rejects malformed commands)
└─────────────────┬───────────────┘
                  ▼
┌─────────────────────────────────┐
│     Security Policy Engine      │ (Classifies risk: LOW, MEDIUM, HIGH, CRITICAL)
└─────────────────┬───────────────┘
                  ▼
┌─────────────────────────────────┐
│     Command Safety Filter       │ (Blocks destructive patterns: format, diskpart)
└─────────────────┬───────────────┘
                  ▼
┌─────────────────────────────────┐
│ Path Sanitization & Inspection  │ (Blocks path traversal & system roots)
└─────────────────┬───────────────┘
                  ▼
┌─────────────────────────────────┐
│  Explicit User Confirmation     │ (Mandatory for HIGH and CRITICAL actions)
└─────────────────┬───────────────┘
                  ▼
┌─────────────────────────────────┐
│        Tool Execution           │ (Controlled OS APIs only)
└─────────────────┬───────────────┘
                  ▼
┌─────────────────────────────────┐
│  Physical Verification Engine   │ (Verifies actual change on disk/process)
└─────────────────┬───────────────┘
                  ▼
┌─────────────────────────────────┐
│ Immutable Security Audit Log    │ (logs/audit.log with redacted credentials)
└─────────────────────────────────┘
```

The LLM is never given unrestricted access to `cmd.exe`, PowerShell, or Bash. All execution happens through dedicated, bounded Python tool methods.

---

## 2. Risk Classification Matrix

Operations are categorized into four distinct risk tiers:

| Tier | Definition | Examples | Approval Requirement |
| :--- | :--- | :--- | :--- |
| **LOW** | Read-only operations that do not modify state. | `filesystem.list_directory`, `system.get_storage_info`, `processes.list`, `gui.read_text`, `browser.read_page` | Auto-approved |
| **MEDIUM**| Standard non-destructive write operations within user space. | `filesystem.create_directory`, `filesystem.create_file`, `applications.launch`, `gui.type_text`, `browser.search` | Auto-approved |
| **HIGH** | State mutations that delete data, stop processes, or execute administrative scripts. | `filesystem.delete`, `processes.terminate`, `applications.close`, `cli.execute_powershell` | **Explicit User Confirmation Required** |
| **CRITICAL** | Irreversible, destructive, or system-compromising actions. | Formatting drives, deleting Windows system directories, disabling Windows Defender, modifying registry hives. | **Strictly Forbidden / Blocked** |

---

## 3. Destructive Command Protection

The `CommandSafetyFilter` (`security/command_filter.py`) inspects all PowerShell scripts and shell commands prior to dispatch.

### Explicitly Forbidden Commands (Non-Bypassable)
The following commands are hard-blocked and will throw `DangerousCommandError`:
- Volume formatting: `format C:`, `format D:`
- Low-level disk partitioning: `diskpart`
- Boot configuration alterations: `bcdedit`, `bootrec`
- Antivirus tampering: `Set-MpPreference -DisableRealtimeMonitoring $true`
- Firewall shutdown: `netsh advfirewall set ... state off`
- Credential dumping tools: `mimikatz`, `invoke-mimikatz`
- Recursive destruction of system roots: `rd /s C:\Windows`, `Remove-Item C:\Windows -Recurse`
- Core registry hive deletion: `reg delete HKLM\SAM`

### High-Risk Monitored Commands (Requires Confirmation)
- Recursive deletions: `Remove-Item -Recurse`, `del /s`
- Process termination: `Stop-Process`, `taskkill /F`
- Execution policy adjustments: `Set-ExecutionPolicy`
- System restarts and shutdowns: `Restart-Computer`, `Stop-Computer`, `shutdown`

---

## 4. Filesystem Path Sanitization

Path resolution (`tools/filesystem.py`) applies strict constraints:

1. **Resolution**: Relative paths are anchored to the user's Desktop or Documents directory by default.
2. **Path Traversal Protection**: Sequences such as `../../` that resolve outside permissible trees are rejected.
3. **Protected Directory Guard**: Targets are validated against:
   - `C:\Windows` and `C:\Windows\System32`
   - `C:\Program Files` and `C:\Program Files (x86)`
   - `C:\Users\Default`
   - `/etc`, `/bin`, `/usr/bin`, `/sbin`
4. Any attempt to write to or delete within these protected hierarchies immediately raises a `SecurityError`.

---

## 5. Explicit User Confirmation Mechanism

For any `HIGH` risk action:
1. The assistant pauses execution.
2. A `ConfirmationRequest` is issued detailing the tool name, arguments, target path, and risk level.
3. The user is prompted via CLI:
   ```text
   ============================================================
   SECURITY AUTHORIZATION REQUIRED [HIGH]
   Action:      filesystem.delete
   Description: Action 'filesystem.delete' with args {'path': 'Projects', 'recursive': True}
   Warning:     This operation has elevated system impact.
   ============================================================
   Do you confirm this action? [yes/NO]:
   ```
4. The system requires an explicit affirmative response (`yes`, `y`, `confirm`).
5. Ambiguous statements or cancellations immediately abort the operation with `ConfirmationDeniedError`. The LLM cannot override or bypass this check.

---

## 6. Audit Logging & Credential Redaction

All security events, tool invocations, and authorizations are recorded in `data/logs/audit.log`.

- **Structured Format**: Each record is written as a structured JSON object containing timestamp, user request, action, tool name, arguments, risk rating, confirmation status, duration, and verification results.
- **Sensitive Data Scrubbing**: The `SensitiveDataFilter` scrubs passwords, API keys, bearer tokens, and private secrets from log output using regex pattern matching.
