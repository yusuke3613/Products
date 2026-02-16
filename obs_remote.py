import streamlit as st
import base64
from obswebsocket import obsws, requests
from PIL import Image
from io import BytesIO
import time

# --- セッション保持 ---
if 'connected' not in st.session_state:
    st.session_state['connected'] = False
if 'scenes' not in st.session_state:
    st.session_state['scenes'] = []
if 'img' not in st.session_state:
    st.session_state['img'] = None

st.title("❄️ 雪まつり OBSリモコン (最終調整版)")

# サイドバー
st.sidebar.title("接続設定")
host = st.sidebar.text_input("IP (VPN)", value="100.x.x.x")
port = st.sidebar.number_input("Port", value=****)
password = st.sidebar.text_input("PW", type="password")

# --- 核心：どんな階層からでもデータを抜く関数 ---
def find_data(obj, key):
    """
    datainの中にある辞書を再帰的に探し、目的のキー(sceneName等)を抽出する
    """
    if isinstance(obj, dict):
        if key in obj:
            return obj[key]
        for v in obj.values():
            result = find_data(v, key)
            if result: return result
    elif isinstance(obj, list):
        for item in obj:
            result = find_data(item, key)
            if result: return result
    return None

def get_obs_data_safe(h, p, pw):
    try:
        ws = obsws(h, p, pw)
        ws.connect()
        
        # 1. シーンリスト
        res_scenes = ws.call(requests.GetSceneList())
        # 'scenes' というリストが入っている階層を自動で探す
        raw_scenes = find_data(res_scenes.datain, 'scenes')
        scenes = [s['sceneName'] for s in raw_scenes] if raw_scenes else []
        
        # 2. 現在の番組シーン名
        res_curr = ws.call(requests.GetCurrentProgramScene())
        current_scene = find_data(res_curr.datain, 'currentProgramSceneName')
        
        # 3. 画像取得
        res_img = ws.call(requests.GetSourceScreenshot(
            sourceName=current_scene,
            imageFormat="jpg",
            imageWidth=400,
            imageQuality=40
        ))
        
        # 'imageData' を自動で探す
        img_b64 = find_data(res_img.datain, 'imageData')
        
        current_image = None
        if img_b64:
            if "," in img_b64: img_b64 = img_b64.split(",")[1]
            current_image = Image.open(BytesIO(base64.b64decode(img_b64)))
            
        ws.disconnect()
        return scenes, current_image, None
    except Exception as e:
        return [], None, str(e)

# --- メインロジック ---
if st.sidebar.button("接続 / 更新"):
    with st.spinner('階層を解析中...'):
        scenes, img, error = get_obs_data_safe(host, port, password)
        if error:
            st.sidebar.error(f"接続失敗: {error}")
        else:
            st.session_state['scenes'] = scenes
            st.session_state['img'] = img
            st.session_state['connected'] = True
            st.rerun()

if st.session_state['connected']:
    if st.session_state['img']:
        st.image(st.session_state['img'], use_container_width=True, caption="PREVIEW")
    else:
        st.warning("接続は成功しましたが、画像データが見つかりませんでした。")
    
    st.divider()
    st.write("シーン切り替え:")
    cols = st.columns(2)
    for i, name in enumerate(st.session_state['scenes']):
        with cols[i % 2]:
            if st.button(name, key=f"btn_{name}", use_container_width=True):
                try:
                    ws_switch = obsws(host, port, password)
                    ws_switch.connect()
                    ws_switch.call(requests.SetCurrentProgramScene(sceneName=name))
                    ws_switch.disconnect()
                    time.sleep(1)
                    st.rerun()
                except Exception as e:
                    st.error(f"切り替えエラー: {e}")
