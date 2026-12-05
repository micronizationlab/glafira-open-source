use tauri::{
    image::Image,
    menu::{Menu, MenuItem, PredefinedMenuItem},
    tray::TrayIconBuilder,
    Emitter, Manager,
};

const ICON_SIZE: u32 = 32;

fn tray_icon() -> Image<'static> {
    let petals = [
        (16.0_f32, 7.0_f32),
        (24.5, 13.0),
        (21.5, 23.0),
        (10.5, 23.0),
        (7.5, 13.0),
    ];
    let mut rgba = Vec::with_capacity((ICON_SIZE * ICON_SIZE * 4) as usize);

    for y in 0..ICON_SIZE {
        for x in 0..ICON_SIZE {
            let px = x as f32 + 0.5;
            let py = y as f32 + 0.5;
            let in_petal = petals.iter().any(|(cx, cy)| {
                let dx = px - cx;
                let dy = py - cy;
                dx * dx + dy * dy <= 7.0 * 7.0
            });
            let dx = px - 16.0;
            let dy = py - 16.0;
            let in_center = dx * dx + dy * dy <= 4.5 * 4.5;

            if in_center {
                rgba.extend_from_slice(&[248, 255, 249, 255]);
            } else if in_petal {
                rgba.extend_from_slice(&[35, 177, 112, 255]);
            } else {
                rgba.extend_from_slice(&[0, 0, 0, 0]);
            }
        }
    }

    Image::new_owned(rgba, ICON_SIZE, ICON_SIZE)
}

fn show_window(app: &tauri::AppHandle) {
    if let Some(window) = app.get_webview_window("main") {
        let _ = window.show();
        let _ = window.set_focus();
    }
}

fn mode_for_menu_id(id: &str) -> Option<&'static str> {
    match id {
        "mode_desktop" => Some("desktop"),
        "mode_server" => Some("server"),
        _ => None,
    }
}

fn select_mode(app: &tauri::AppHandle, mode: &'static str) {
    show_window(app);
    if let Some(window) = app.get_webview_window("main") {
        let _ = window.emit("glafira://mode-change", mode);
    }
}

fn main() {
    tauri::Builder::default()
        .setup(|app| {
            let desktop = MenuItem::with_id(app, "mode_desktop", "GLAFIRA Desktop", true, None::<&str>)?;
            let server = MenuItem::with_id(app, "mode_server", "GLAFIRA Server", true, None::<&str>)?;
            let separator = PredefinedMenuItem::separator(app)?;
            let open = MenuItem::with_id(app, "open", "Открыть GLAFIRA", true, None::<&str>)?;
            let quit = MenuItem::with_id(app, "quit", "Выход", true, None::<&str>)?;
            let menu = Menu::with_items(app, &[&desktop, &server, &separator, &open, &quit])?;

            TrayIconBuilder::new()
                .menu(&menu)
                .tooltip("GLAFIRA")
                .icon(tray_icon())
                .show_menu_on_left_click(true)
                .on_menu_event(|app, event| match event.id.as_ref() {
                    "mode_desktop" | "mode_server" => {
                        if let Some(mode) = mode_for_menu_id(event.id.as_ref()) {
                            select_mode(app, mode);
                        }
                    }
                    "open" => show_window(app),
                    "quit" => app.exit(0),
                    _ => {}
                })
                .build(app)?;

            Ok(())
        })
        .on_window_event(|window, event| {
            if let tauri::WindowEvent::CloseRequested { api, .. } = event {
                api.prevent_close();
                let _ = window.hide();
            }
        })
        .run(tauri::generate_context!())
        .expect("failed to run GLAFIRA Mother Desktop");
}
#[cfg(test)]
mod tests {
    use super::mode_for_menu_id;

    #[test]
    fn tray_menu_selects_only_the_two_supported_modes() {
        assert_eq!(mode_for_menu_id("mode_desktop"), Some("desktop"));
        assert_eq!(mode_for_menu_id("mode_server"), Some("server"));
        assert_eq!(mode_for_menu_id("open"), None);
        assert_eq!(mode_for_menu_id("quit"), None);
        assert_eq!(mode_for_menu_id("unknown"), None);
    }
}
