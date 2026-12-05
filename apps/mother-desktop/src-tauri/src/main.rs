use tauri::{
    image::Image,
    menu::{Menu, MenuItem},
    tray::TrayIconBuilder,
    Manager,
};

const ICON_SIZE: u32 = 32;

#[derive(Debug, PartialEq, Eq)]
enum TrayAction {
    Open,
    Quit,
    Ignore,
}

fn tray_action(id: &str) -> TrayAction {
    match id {
        "open" => TrayAction::Open,
        "quit" => TrayAction::Quit,
        _ => TrayAction::Ignore,
    }
}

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

fn main() {
    tauri::Builder::default()
        .setup(|app| {
            let open = MenuItem::with_id(
                app,
                "open",
                "Открыть GLAFIRA Server Desktop",
                true,
                None::<&str>,
            )?;
            let quit = MenuItem::with_id(app, "quit", "Выход", true, None::<&str>)?;
            let menu = Menu::with_items(app, &[&open, &quit])?;

            TrayIconBuilder::new()
                .menu(&menu)
                .tooltip("GLAFIRA Server Desktop")
                .icon(tray_icon())
                .show_menu_on_left_click(true)
                .on_menu_event(|app, event| match tray_action(event.id.as_ref()) {
                    TrayAction::Open => show_window(app),
                    TrayAction::Quit => app.exit(0),
                    TrayAction::Ignore => {}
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
        .expect("failed to run GLAFIRA Server Desktop");
}

#[cfg(test)]
mod tests {
    use super::{tray_action, TrayAction};

    #[test]
    fn tray_exposes_only_open_and_exit_actions() {
        assert_eq!(tray_action("open"), TrayAction::Open);
        assert_eq!(tray_action("quit"), TrayAction::Quit);
        assert_eq!(tray_action("mode_desktop"), TrayAction::Ignore);
        assert_eq!(tray_action("mode_server"), TrayAction::Ignore);
        assert_eq!(tray_action("unknown"), TrayAction::Ignore);
    }
}
