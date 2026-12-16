// jsdom lacks ResizeObserver, which Vuetify layout components use.
globalThis.ResizeObserver ??= class {
  observe() {}
  unobserve() {}
  disconnect() {}
}
