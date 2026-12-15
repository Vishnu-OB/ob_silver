// Copyright (c) 2026, vishnu and contributors
// For license information, please see license.txt

(() => {
	const SidebarProto = frappe.ui?.Sidebar?.prototype;
	if (!SidebarProto || SidebarProto.__ob_silver_shell_guard) return;
	SidebarProto.__ob_silver_shell_guard = true;

	const is_jewellery_shell = (sidebar, shell) =>
		!!shell && sidebar.app_for_sidebar(shell) === "ob_silver";

	const is_erpnext_shell = (sidebar, shell) =>
		!!shell && sidebar.app_for_sidebar(shell) === "erpnext";

	const orig_module_for_workspace = SidebarProto.module_for_workspace;
	SidebarProto.module_for_workspace = function (name) {
		if (name === "Ob Silver" && frappe.boot.module_sidebars?.["Rates and Masters"]) {
			return "Rates and Masters";
		}
		return orig_module_for_workspace.call(this, name);
	};

	const orig_get_modules_linking = SidebarProto.get_modules_linking;
	SidebarProto.get_modules_linking = function (link_to, link_type = null) {
		const modules = orig_get_modules_linking.call(this, link_to, link_type);
		if (
			link_to === "Ob Silver" &&
			link_type === "Workspace" &&
			modules.includes("Rates and Masters")
		) {
			return ["Rates and Masters", ...modules.filter((m) => m !== "Rates and Masters")];
		}
		return modules;
	};

	const orig_crosses_app = SidebarProto.crosses_app;
	SidebarProto.crosses_app = function (shell, entity_shell) {
		// ob_silver extends ERPNext workflows; opening shared ERPNext docs stays in the active dock.
		if (is_jewellery_shell(this, shell) && is_erpnext_shell(this, entity_shell)) {
			return false;
		}
		return orig_crosses_app.call(this, shell, entity_shell);
	};

	const orig_shell_for_route = SidebarProto.shell_for_route;
	SidebarProto.shell_for_route = function (route) {
		const resolved = orig_shell_for_route.call(this, route);
		if (
			!route?.length ||
			route[0] === "Workspaces" ||
			!frappe.router?.is_jump ||
			!is_jewellery_shell(this, this.current_module) ||
			!is_erpnext_shell(this, resolved)
		) {
			return resolved;
		}

		const entity = this.entity_from_route(route);
		const kind = this.link_type_from_route(route);
		const linking = entity
			? this.get_modules_linking(entity, kind).filter(
					(shell) => shell !== "Ob Silver" && is_jewellery_shell(this, shell)
				)
			: [];

		return linking[0] || this.current_module;
	};
})();
