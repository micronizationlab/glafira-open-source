use glafira_rust_plugin_host::{invoke, registry, RuntimeLimits};
use serde_json::Value;
use std::{
    collections::HashMap,
    env, fs,
    io::{self, Read},
    path::Path,
};

fn json_map<T: serde::de::DeserializeOwned>(path: &str) -> Result<T, String> {
    serde_json::from_slice(&fs::read(path).map_err(|_| format!("cannot read {path}"))?)
        .map_err(|_| format!("invalid JSON in {path}"))
}
fn main() {
    if let Err(error) = run() {
        eprintln!("plugin-host: {error}");
        std::process::exit(2);
    }
}
fn run() -> Result<(), String> {
    let args: Vec<String> = env::args().collect();
    match args.get(1).map(String::as_str) {
        Some("list") if args.len() == 3 => {
            for id in registry::list(Path::new(&args[2]))? { println!("{id}"); }
        }
        Some("enable") | Some("disable") if args.len() == 4 => {
            registry::set_enabled(Path::new(&args[2]), &args[3], args[1] == "enable")?;
        }
        Some("install") if args.len() == 6 => {
            let trust: HashMap<String, String> = json_map(&args[4])?;
            let grants: HashMap<String, Vec<String>> = json_map(&args[5])?;
            let path = registry::install(Path::new(&args[2]), Path::new(&args[3]), &trust, &grants)?;
            println!("{}", path.display());
        }
        Some("inspect") | Some("run") if args.len() == 5 => {
            let trust: HashMap<String, String> = json_map(&args[3])?;
            let grants: HashMap<String, Vec<String>> = json_map(&args[4])?;
            let package_dir = Path::new(&args[2]);
            let registry_root = package_dir.parent().ok_or("plugin package has no registry root")?;
            let _lock = registry::RegistryLock::acquire(registry_root)?;
            let package = registry::verify(package_dir, &trust, &grants)?;
            if args[1] == "inspect" {
                println!("{}", serde_json::to_string_pretty(package.manifest()).map_err(|_| "manifest display failed")?);
            } else {
                if !registry::is_enabled(package_dir) { return Err("plugin is disabled".into()); }
                let mut input = Vec::new();
                io::stdin().take(65_537).read_to_end(&mut input).map_err(|_| "stdin read failed")?;
                let output = invoke(&package, &input, RuntimeLimits::default())?;
                let value: Value = serde_json::from_slice(&output).map_err(|_| "invalid plugin result")?;
                println!("{}", value);
            }
        }
        _ => return Err("usage: plugin-host list <root> | enable|disable <root> <id> | install <source> <root> <trust.json> <grants.json> | inspect|run <package> <trust.json> <grants.json>".into()),
    }
    Ok(())
}
