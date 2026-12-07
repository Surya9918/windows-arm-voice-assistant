# Tool Reference & Schema Catalog

This catalog documents the 51 registered tools in the assistant's `ToolRegistry`. Each tool implements standard `name`, `description`, `parameters`, `risk_level`, `execute()`, and deterministic `verify()` methods.

---

## 1. Filesystem Tools (`tools/filesystem.py`)

| Tool | Risk Level | Description | Deterministic Verification |
| :--- | :--- | :--- | :--- |
| `filesystem.create_directory` | `MEDIUM` | Creates directory at target path (defaults to Desktop). | Checks directory existence on disk. |
| `filesystem.create_file` | `MEDIUM` | Creates file with initial content. | Checks file existence and size. |
| `filesystem.write_file` | `MEDIUM` | Writes or appends text to a file. | Reads back and asserts content matches. |
| `filesystem.read_file` | `LOW` | Reads text lines from an existing file. | Validates file presence before read. |
| `filesystem.list_directory` | `LOW` | Lists directory contents with metadata. | Read-only inspection. |
| `filesystem.search` | `LOW` | Recursively searches for files matching a query. | Read-only glob inspection. |
| `filesystem.copy` | `MEDIUM` | Copies a file or folder to a new destination. | Asserts destination exists on disk. |
| `filesystem.move` | `MEDIUM` | Moves a file or folder. | Asserts destination exists and source removed. |
| `filesystem.rename` | `MEDIUM` | Renames a file or folder. | Asserts new name exists and old removed. |
| `filesystem.delete` | `HIGH` | Deletes a file or directory tree. | **Requires explicit confirmation**; confirms absence. |

---

## 2. System Diagnostics & Telemetry (`tools/system.py`)

| Tool | Risk Level | Description |
| :--- | :--- | :--- |
| `system.get_storage_info` | `LOW` | Retrieves drive total, used, and free disk space. |
| `system.get_system_info` | `LOW` | Inspects OS version, CPU architecture, and kernel info. |
| `system.get_cpu_info` | `LOW` | Inspects CPU core count, processor model, and architecture. |
| `system.get_ram_info` | `LOW` | Retrieves total, free, and used physical memory. |
| `system.get_battery_status`| `LOW` | Checks battery percentage and charging state. |
| `system.get_network_status`| `LOW` | Inspects active network adapter connectivity and IP addresses. |

---

## 3. Process Management Tools (`tools/processes.py`)

| Tool | Risk Level | Description | Deterministic Verification |
| :--- | :--- | :--- | :--- |
| `processes.list` | `LOW` | Lists running system processes. | Read-only process table query. |
| `processes.find` | `LOW` | Searches for active processes by executable name. | Read-only process table search. |
| `processes.start` | `MEDIUM` | Launches a background process command. | Asserts PID created. |
| `processes.terminate` | `HIGH` | Terminates process by PID or image name. | **Requires explicit confirmation**; confirms process is gone. |

---

## 4. Application Control Tools (`tools/applications.py`)

| Tool | Risk Level | Description | Deterministic Verification |
| :--- | :--- | :--- | :--- |
| `applications.launch` | `MEDIUM` | Launches a Windows application by name. | Confirms process/window handle active. |
| `applications.find` | `LOW` | Searches for running application instances. | Queries active window and process list. |
| `applications.detect` | `LOW` | Checks whether an application is running. | Returns boolean presence. |
| `applications.is_running`| `LOW` | Direct query check for running application. | Returns boolean presence. |
| `applications.focus` | `LOW` | Sets foreground focus to an application window. | Asserts window activated. |
| `applications.close` | `HIGH` | Closes specified app or the one just opened. | **Requires explicit confirmation**; confirms process exit. |

---

## 5. Controlled Command-Line & PowerShell (`tools/cli.py`)

| Tool | Risk Level | Description | Security & Verification |
| :--- | :--- | :--- | :--- |
| `cli.execute_powershell` | `HIGH` | Executes controlled PowerShell command block. | Inspected by `CommandSafetyFilter`, audited, verifies exit code 0. |

---

## 6. Windows Native GUI Automation (`tools/gui.py`)

| Tool | Risk Level | Description | Deterministic Verification |
| :--- | :--- | :--- | :--- |
| `gui.find_window` | `LOW` | Finds window by title substring. | Confirms window handle existence. |
| `gui.find_control` | `LOW` | Locates specific UI element (Edit, Button). | Returns element presence without mutating. |
| `gui.focus` | `LOW` | Activates and sets focus to window. | Verifies active window state. |
| `gui.click` | `MEDIUM` | Clicks a specific UI button or control. | Asserts click dispatched. |
| `gui.double_click` | `MEDIUM` | Double-clicks a specific UI control. | Asserts double-click dispatched. |
| `gui.type_text` | `MEDIUM` | Types text into active edit control. | **Reads back control text** to verify exact match. |
| `gui.read_text` | `LOW` | Reads text from active control or document. | Returns text content. |
| `gui.keyboard_press` | `LOW` | Sends keyboard shortcut (e.g. Enter, Tab). | Asserts key dispatched. |

---

## 7. Interactive Browser Automation (`tools/browser.py`)

| Tool | Risk Level | Description | Deterministic Verification |
| :--- | :--- | :--- | :--- |
| `browser.open` | `LOW` | Launches or connects to browser session. | Verifies browser session active. |
| `browser.navigate` | `MEDIUM` | Navigates to a target URL. | Asserts URL/title updated from `about:blank`. |
| `browser.back` | `LOW` | Navigates back in browser history. | Confirms URL updated to previous history. |
| `browser.forward` | `LOW` | Navigates forward in browser history. | Confirms URL updated to forward history. |
| `browser.refresh` | `LOW` | Reloads the current page. | Confirms page reload completed. |
| `browser.get_page_title`| `LOW` | Returns current webpage title. | Read-only. |
| `browser.get_current_url`| `LOW` | Returns current active URL. | Read-only. |
| `browser.get_text` | `LOW` | Extracts clean text content from webpage. | Read-only. |
| `browser.find_element` | `LOW` | Locates element by CSS selector or ID. | Checks element visibility/presence. |
| `browser.click` | `MEDIUM` | Clicks an interactive element or link. | Protected against payment/checkout triggers. |
| `browser.type` | `MEDIUM` | Types text into input field or textarea. | Protected against password submission. |
| `browser.select` | `MEDIUM` | Selects option from dropdown. | Asserts option selected. |
| `browser.press` | `LOW` | Sends key event to browser page. | Asserts key event sent. |
| `browser.wait` | `LOW` | Pauses for dynamic JS content. | Times pause. |
| `browser.screenshot_optional` | `LOW` | Captures optional screenshot. | Asserts image file written. |
| `browser.search` | `MEDIUM` | Performs web search and opens results. | Asserts results page loaded. |
