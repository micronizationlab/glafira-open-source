use crate::VerifiedPackage;
use serde_json::{json, Value};
use wasmtime::{Config, Engine, Linker, Module, Store, StoreLimits, StoreLimitsBuilder};

#[derive(Clone, Copy, Debug)]
pub struct RuntimeLimits {
    pub fuel: u64,
    pub memory_bytes: usize,
    pub input_bytes: usize,
    pub output_bytes: usize,
}

impl Default for RuntimeLimits {
    fn default() -> Self {
        Self {
            fuel: 2_000_000,
            memory_bytes: 16 * 1024 * 1024,
            input_bytes: 64 * 1024,
            output_bytes: 64 * 1024,
        }
    }
}

struct HostState {
    limits: StoreLimits,
}

/// Compile and instantiate a signed module before installation is promoted.
/// This validates the fixed ABI without invoking the plugin entrypoint.
pub fn validate_package(package: &VerifiedPackage, limits: RuntimeLimits) -> Result<(), String> {
    let mut config = Config::new();
    config.consume_fuel(true);
    config.max_wasm_stack(1024 * 1024);
    let engine = Engine::new(&config).map_err(|_| "Wasmtime engine initialization failed")?;
    let module =
        Module::new(&engine, package.wasm_bytes()).map_err(|_| "plugin module is invalid")?;
    if module.imports().next().is_some() {
        return Err("plugin imports are denied; host ABI v1 exposes no ambient imports".into());
    }
    let limits_state = StoreLimitsBuilder::new()
        .memory_size(limits.memory_bytes)
        .memories(1)
        .tables(1)
        .table_elements(10_000)
        .instances(1)
        .build();
    let mut store = Store::new(
        &engine,
        HostState {
            limits: limits_state,
        },
    );
    store.limiter(|state| &mut state.limits);
    store
        .set_fuel(limits.fuel)
        .map_err(|_| "could not set plugin fuel budget")?;
    let linker = Linker::<HostState>::new(&engine);
    let instance = linker
        .instantiate(&mut store, &module)
        .map_err(|_| "plugin module failed bounded ABI preflight")?;
    instance
        .get_memory(&mut store, "memory")
        .ok_or("plugin must export memory")?;
    instance
        .get_typed_func::<i32, i32>(&mut store, "alloc")
        .map_err(|_| "plugin must export alloc(i32)->i32")?;
    instance
        .get_typed_func::<(i32, i32), i64>(&mut store, "plugin_run")
        .map_err(|_| "plugin must export plugin_run(i32,i32)->i64")?;
    Ok(())
}

pub fn invoke(
    package: &VerifiedPackage,
    input: &[u8],
    limits: RuntimeLimits,
) -> Result<Vec<u8>, String> {
    if input.len() > limits.input_bytes {
        return Err("plugin input exceeds limit".into());
    }
    let request = json!({
        "abi_version": 1,
        "input": serde_json::from_slice::<Value>(input).map_err(|_| "input must be JSON")?,
        "granted_capabilities": package.granted_capabilities(),
    });
    let request = serde_json::to_vec(&request).map_err(|_| "request encoding failed")?;
    if request.len() > limits.input_bytes {
        return Err("encoded plugin request exceeds limit".into());
    }

    let mut config = Config::new();
    config.consume_fuel(true);
    config.max_wasm_stack(1024 * 1024);
    let engine = Engine::new(&config).map_err(|_| "Wasmtime engine initialization failed")?;
    let module =
        Module::new(&engine, package.wasm_bytes()).map_err(|_| "plugin module is invalid")?;
    if module.imports().next().is_some() {
        return Err("plugin imports are denied; host ABI v1 exposes no ambient imports".into());
    }

    let limits_state = StoreLimitsBuilder::new()
        .memory_size(limits.memory_bytes)
        .memories(1)
        .tables(1)
        .table_elements(10_000)
        .instances(1)
        .build();
    let mut store = Store::new(
        &engine,
        HostState {
            limits: limits_state,
        },
    );
    store.limiter(|state| &mut state.limits);
    store
        .set_fuel(limits.fuel)
        .map_err(|_| "could not set plugin fuel budget")?;

    let linker = Linker::<HostState>::new(&engine);
    let instance = linker
        .instantiate(&mut store, &module)
        .map_err(|_| "plugin instantiation failed")?;
    let memory = instance
        .get_memory(&mut store, "memory")
        .ok_or("plugin must export memory")?;
    let alloc = instance
        .get_typed_func::<i32, i32>(&mut store, "alloc")
        .map_err(|_| "plugin must export alloc(i32)->i32")?;
    let run = instance
        .get_typed_func::<(i32, i32), i64>(&mut store, "plugin_run")
        .map_err(|_| "plugin must export plugin_run(i32,i32)->i64")?;

    let input_ptr = alloc
        .call(&mut store, request.len() as i32)
        .map_err(|_| "plugin allocation failed")?;
    if input_ptr < 0 {
        return Err("plugin returned invalid input pointer".into());
    }
    memory
        .write(&mut store, input_ptr as usize, &request)
        .map_err(|_| "plugin input write exceeded memory")?;
    let packed = run
        .call(&mut store, (input_ptr, request.len() as i32))
        .map_err(|_| "plugin execution failed or exhausted fuel")? as u64;
    let output_ptr = (packed >> 32) as u32 as usize;
    let output_len = (packed & 0xffff_ffff) as usize;
    if output_len > limits.output_bytes {
        return Err("plugin output exceeds limit".into());
    }
    let mut output = vec![0; output_len];
    memory
        .read(&store, output_ptr, &mut output)
        .map_err(|_| "plugin output pointer is outside memory")?;
    serde_json::from_slice::<Value>(&output).map_err(|_| "plugin output must be JSON")?;
    Ok(output)
}
