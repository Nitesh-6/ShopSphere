from __future__ import annotations

import os
from pprint import pformat
import sys
from pathlib import Path

import httpx
import streamlit as st
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

load_dotenv()


def main() -> None:
    st.set_page_config(page_title="ShopSphere Live Assistant", page_icon="🛍️", layout="wide")
    st.title("ShopSphere Live Assistant")
    st.caption("Real-time demo UI backed by FastAPI")

    with st.sidebar:
        st.subheader("Backend")
        api_url = st.text_input("API URL", value="http://127.0.0.1:8000")
        mode = st.selectbox("Mode", ["auto", "basic", "deep", "orchestrator"], index=0)
        session_id = st.text_input("Session ID", value="demo-session")
        show_debug_payload = st.checkbox("Show debug payload", value=False)
        if st.button("Check Health", use_container_width=True):
            try:
                health = httpx.get(f"{api_url}/health", timeout=10).json()
                st.success("Backend reachable")
                st.code(pformat(health), language="python")
            except Exception as exc:
                st.error(f"Health check failed: {exc}")

    if "messages" not in st.session_state:
        st.session_state.messages = []
    if "last_result" not in st.session_state:
        st.session_state.last_result = None

    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    prompt = st.chat_input("Ask ShopSphere something...")
    if prompt:
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        try:
            # Use streaming endpoint for real-time response
            with st.chat_message("assistant"):
                stream_placeholder = st.empty()
                full_response = ""
                
                try:
                    with httpx.stream(
                        "POST",
                        f"{api_url}/chat/stream",
                        json={"query": prompt, "mode": mode, "session_id": session_id},
                        timeout=60,
                    ) as response:
                        if response.status_code == 200:
                            # Parse Server-Sent Events stream
                            for line in response.iter_lines():
                                if line.startswith("data: "):
                                    data_content = line[6:]  # Remove "data: " prefix
                                    
                                    # Check for end marker
                                    if data_content == "[DONE]":
                                        break
                                    
                                    # Check for errors
                                    if data_content.startswith("ERROR:"):
                                        error_msg = data_content[6:].strip()
                                        stream_placeholder.error(error_msg)
                                        break
                                    
                                    # Accumulate response and display
                                    full_response += data_content
                                    stream_placeholder.markdown(full_response)
                            
                            # Store the complete response
                            st.session_state.last_result = {"response": full_response}
                        else:
                            # Streaming bodies must be read before .json(); never mix iter_lines with .json().
                            response.read()
                            try:
                                data = response.json()
                            except Exception:
                                data = {
                                    "message": response.text or "Something went wrong. Please try again.",
                                    "status_code": response.status_code,
                                }
                            error_msg = str(data.get("message", "Something went wrong. Please try again."))
                            status_code = int(data.get("status_code", response.status_code))

                            if status_code == 400:
                                full_response = error_msg
                            elif status_code == 503:
                                full_response = (
                                    "The service is temporarily unavailable. "
                                    f"{error_msg}"
                                )
                            else:
                                full_response = (
                                    "We ran into a problem talking to the assistant. "
                                    f"{error_msg}"
                                )

                            stream_placeholder.markdown(full_response)
                            st.session_state.last_result = data
                            
                except Exception as stream_exc:
                    full_response = f"Stream error: {str(stream_exc)}"
                    stream_placeholder.error(full_response)
                    
        except Exception as exc:
            with st.chat_message("assistant"):
                st.error(f"Connection error: {str(exc)}")
            full_response = f"Connection error: {str(exc)}"
            st.session_state.last_result = None

        # Add to message history
        if full_response:
            st.session_state.messages.append({"role": "assistant", "content": full_response})

    if show_debug_payload and st.session_state.last_result:
        st.markdown("### Latest Agent Payload")
        st.code(pformat(st.session_state.last_result), language="python")


if __name__ == "__main__":
    main()

