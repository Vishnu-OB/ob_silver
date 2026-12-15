# Copyright (c) 2026, vishnu and contributors
# For license information, please see license.txt

HOME_SHELL = "Rates and Masters"


def extend_bootinfo(bootinfo):
	"""Anchor the Ob Silver workspace and docked entities to the 7 Dock sidebars."""
	module_sidebars = bootinfo.get("module_sidebars")
	if not module_sidebars:
		return

	jewellery_shells = [
		shell for shell, sidebar in module_sidebars.items() if sidebar.get("app") == "ob_silver"
	]
	if not jewellery_shells:
		return

	anchor = HOME_SHELL if HOME_SHELL in module_sidebars else jewellery_shells[0]
	for shell in jewellery_shells:
		workspaces = module_sidebars[shell].get("workspaces") or []
		if shell == anchor:
			if "Ob Silver" not in workspaces:
				module_sidebars[shell]["workspaces"] = ["Ob Silver", *workspaces]
		elif "Ob Silver" in workspaces:
			module_sidebars[shell]["workspaces"] = [ws for ws in workspaces if ws != "Ob Silver"]

	if bootinfo.get("home_shell") in jewellery_shells and bootinfo.get("home_shell") != anchor:
		bootinfo["home_shell"] = anchor

	# Prefer a Dock sidebar over the un-docked "Ob Silver" aggregate sidebar for canonical lookups.
	dock_owners = {}
	for shell in jewellery_shells:
		if shell == "Ob Silver":
			continue
		for item in module_sidebars[shell].get("items") or []:
			if item.get("link_to") and item.get("is_default_module"):
				dock_owners.setdefault((item.get("link_type"), item["link_to"]), shell)

	entity_module = bootinfo.get("entity_module") or {}
	for (kind, entity), target in dock_owners.items():
		if entity_module.get(entity) == "Ob Silver":
			entity_module[entity] = target
		kind_map = (bootinfo.get("canonical_shell") or {}).get(kind) or {}
		if kind_map.get(entity) == "Ob Silver":
			kind_map[entity] = target
