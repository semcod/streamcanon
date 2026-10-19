//! Encode exact Python builtins in one traversal without a Python validation walk.
//! Float repr remains CPython's; JSON formatting is not RFC 8785/JCS.
use pyo3::create_exception;
use pyo3::exceptions::{PyTypeError, PyValueError};
use pyo3::prelude::*;
use pyo3::pybacked::PyBackedStr;
use pyo3::types::{PyBool, PyBytes, PyDict, PyFloat, PyInt, PyList, PyString, PyTuple};
use std::collections::HashSet;
use std::io::Write;

create_exception!(_native, UnsupportedType, PyTypeError);

fn string(out: &mut Vec<u8>, text: &str) -> PyResult<()> {
    serde_json::to_writer(out, text).map_err(|err| PyValueError::new_err(err.to_string()))
}

struct Encoder {
    output: Vec<u8>,
    active: HashSet<usize>,
}

impl Encoder {
    fn value(&mut self, value: &Bound<'_, PyAny>, depth: usize) -> PyResult<()> {
        if depth > 256 {
            return Err(UnsupportedType::new_err("Native nesting limit exceeded"));
        }
        if value.is_none() {
            self.output.extend_from_slice(b"null");
        } else if let Ok(item) = value.downcast_exact::<PyBool>() {
            self.output
                .extend_from_slice(if item.is_true() { b"true" } else { b"false" });
        } else if value.is_exact_instance_of::<PyInt>() {
            if let Ok(number) = value.extract::<i64>() {
                write!(self.output, "{number}").expect("Vec writes cannot fail");
            } else {
                self.output
                    .extend_from_slice(value.str()?.to_str()?.as_bytes());
            }
        } else if let Ok(item) = value.downcast_exact::<PyFloat>() {
            if !item.value().is_finite() {
                return Err(PyValueError::new_err("Nonfinite JSON number"));
            }
            self.output
                .extend_from_slice(value.repr()?.to_str()?.as_bytes());
        } else if let Ok(item) = value.downcast_exact::<PyString>() {
            string(&mut self.output, item.to_str()?)?;
        } else {
            self.container(value, depth)?;
        }
        Ok(())
    }

    fn container(&mut self, value: &Bound<'_, PyAny>, depth: usize) -> PyResult<()> {
        let identity = value.as_ptr() as usize;
        if !self.active.insert(identity) {
            return Err(PyValueError::new_err("Circular reference detected"));
        }
        let result = if let Ok(items) = value.downcast_exact::<PyDict>() {
            self.object(items, depth)
        } else if let Ok(items) = value.downcast_exact::<PyList>() {
            self.sequence(items.iter(), depth)
        } else if let Ok(items) = value.downcast_exact::<PyTuple>() {
            self.sequence(items.iter(), depth)
        } else {
            Err(UnsupportedType::new_err(
                "Native encoding accepts exact JSON builtins only",
            ))
        };
        self.active.remove(&identity);
        result
    }

    fn object(&mut self, items: &Bound<'_, PyDict>, depth: usize) -> PyResult<()> {
        let mut pairs = Vec::with_capacity(items.len());
        for (key, value) in items.iter() {
            let key = key
                .downcast_into_exact::<PyString>()
                .map_err(|_| UnsupportedType::new_err("JSON objects require string keys"))?;
            pairs.push((PyBackedStr::try_from(key)?, value));
        }
        pairs.sort_unstable_by(|a, b| a.0.cmp(&b.0));
        self.output.push(b'{');
        for (index, (key, value)) in pairs.iter().enumerate() {
            if index > 0 {
                self.output.push(b',');
            }
            string(&mut self.output, key)?;
            self.output.push(b':');
            self.value(value, depth + 1)?;
        }
        self.output.push(b'}');
        Ok(())
    }

    fn sequence<'py>(
        &mut self,
        items: impl Iterator<Item = Bound<'py, PyAny>>,
        depth: usize,
    ) -> PyResult<()> {
        self.output.push(b'[');
        for (index, value) in items.enumerate() {
            if index > 0 {
                self.output.push(b',');
            }
            self.value(&value, depth + 1)?;
        }
        self.output.push(b']');
        Ok(())
    }
}

#[pyfunction]
fn encode<'py>(value: &Bound<'py, PyAny>) -> PyResult<Bound<'py, PyBytes>> {
    let mut encoder = Encoder {
        output: Vec::with_capacity(512),
        active: HashSet::new(),
    };
    encoder.value(value, 0)?;
    Ok(PyBytes::new(value.py(), &encoder.output))
}

#[pymodule]
fn _native(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_function(wrap_pyfunction!(encode, module)?)?;
    module.add("UnsupportedType", module.py().get_type::<UnsupportedType>())?;
    Ok(())
}
