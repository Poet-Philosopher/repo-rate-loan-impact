// Minimal Streamlit custom-component protocol (display only, no return value).
const send = (type, data = {}) =>
  window.parent.postMessage({ isStreamlitMessage: true, type, ...data }, '*');

export const Streamlit = {
  ready: () => send('streamlit:componentReady', { apiVersion: 1 }),
  setHeight: height => send('streamlit:setFrameHeight', { height }),
  onRender: handler => {
    const listener = event => {
      if (event.data && event.data.type === 'streamlit:render') handler(event.data.args || {});
    };
    window.addEventListener('message', listener);
    return () => window.removeEventListener('message', listener);
  }
};
