DROP TABLE IF EXISTS rooms CASCADE;

CREATE TABLE rooms (
    id           SERIAL PRIMARY KEY,
    room_code    VARCHAR(20) UNIQUE NOT NULL,
    room_name    VARCHAR(100) NOT NULL,
    floor        VARCHAR(10) NOT NULL,
    capacity     INT NOT NULL DEFAULT 0,
    equipment    TEXT DEFAULT '',
    description  TEXT DEFAULT '',
    pano_url     VARCHAR(255) DEFAULT '',
    map_x        FLOAT NOT NULL DEFAULT 50.0,
    map_y        FLOAT NOT NULL DEFAULT 50.0
);

INSERT INTO rooms (room_code, room_name, floor, capacity, equipment, description, pano_url, map_x, map_y) VALUES
-- ==================== 4F 空間 ====================
('457', '一般教室', '4F', 60, '單槍投影機、講桌電腦、冷氣', '管理學院四樓一般教室。', 'https://pannellum.org/images/alma.jpg', 6.5, 43.0),
('451', '研討室', '4F', 20, '會議桌椅、投影設備、白板', '管理學院四樓小型研討空間。', 'https://pannellum.org/images/bma-1.jpg', 6.5, 79.0),
('441', '研討室', '4F', 50, '單槍投影機、講桌電腦、冷氣', '管理學院四樓一般教室。', 'https://pannellum.org/images/alma.jpg', 25.1, 84.0),
('443', '一般教室', '4F', 50, '單槍投影機、講桌電腦、冷氣', '管理學院四樓一般教室。', 'https://pannellum.org/images/alma.jpg', 16.0, 88.0),
('432', '國企系會議室', '4F', 20, '會議長桌、投影螢幕、視訊設備', '國企系專用會議空間。', 'https://pannellum.org/images/cerro-toco-0.jpg', 62.5, 88.0),
('427', '會議室', '4F', 40, '大型會議桌、單槍投影機、麥克風', '管理學院四樓中型會議室。', 'https://pannellum.org/images/bma-1.jpg', 83.0, 88.0),

-- ==================== 3F 空間 ====================
('371', '會議廳', '3F', 250, '大型階梯座位、雙投影螢幕、專業音響與無線麥克風', '管理學院大型國際會議廳，適合大型演講與研討會。', 'https://pannellum.org/images/cerro-toco-0.jpg', 28.0, 24.0),
('352', '默契咖啡', '3F', 42, '交誼桌椅、輕食吧台、投影設備', '管理學院三樓複合式交流與活動空間。', 'https://pannellum.org/images/alma.jpg', 6.5, 66.0),
('350', '國企系研討室', '3F', 20, '分組討論桌椅、白板、投影機', '國企系專用小型研討空間。', 'https://pannellum.org/images/bma-1.jpg', 6.5, 79.0),
('331', '一般教室', '3F', 100, '階梯型大教室、單槍投影機、麥克風系統', '管理學院三樓百人大型教室。', 'https://pannellum.org/images/alma.jpg', 71.0, 88.0),
('329', '一般教室', '3F', 60, '單槍投影機、講桌電腦、冷氣', '管理學院三樓一般教室。', 'https://pannellum.org/images/alma.jpg', 78.0, 88.0),
('328', '觀餐系研討室', '3F', 20, '會議桌椅、投影設備、白板', '觀餐系專用研討室。', 'https://pannellum.org/images/bma-1.jpg', 84.5, 88.0),
('320', '經濟系研討室', '3F', 15, '會議桌椅、白板、投影設備', '經濟系專用小型研討室。', 'https://pannellum.org/images/bma-1.jpg', 94.5, 79.0),
('316', '經濟系會議室', '3F', 10, '小型會議桌、視訊螢幕', '經濟系小型會議室。', 'https://pannellum.org/images/cerro-toco-0.jpg', 94.5, 48.0),
('312', '一般教室', '3F', 40, '單槍投影機、講桌電腦、冷氣', '管理學院三樓一般教室。', 'https://pannellum.org/images/alma.jpg', 94.5, 26.0),
('305', '一般教室', '3F', 30, '單槍投影機、講桌電腦、冷氣', '管理學院三樓一般教室。', 'https://pannellum.org/images/alma.jpg', 72.0, 42.0),

-- ==================== 2F 空間 ====================
('268', '會議廳', '2F', 270, '大型階梯座位、大型投影幕、專業音響系統', '管理學院二樓大型階梯會議廳。', 'https://pannellum.org/images/cerro-toco-0.jpg', 28.0, 23.0),
('260', '會議廳', '2F', 120, '會議桌椅、投影設備、麥克風系統', '管理學院二樓西北側大型會議廳。', 'https://pannellum.org/images/bma-1.jpg', 6.5, 19.0),
('255', '會議室', '2F', 30, '會議桌椅、投影機、白板', '管理學院二樓西側會議室。', 'https://pannellum.org/images/bma-1.jpg', 6.5, 52.0),
('241', '個案階梯教室', '2F', 100, '馬蹄形個案討論階梯座位、雙投影設備、麥克風', '管理學院二樓南側個案研討階梯教室。', 'https://pannellum.org/images/cerro-toco-0.jpg', 19.5, 88.0),
('228', '一般教室', '2F', 80, '單槍投影機、講桌電腦、冷氣', '管理學院二樓南側大型一般教室。', 'https://pannellum.org/images/alma.jpg', 68.0, 88.0),
('226', '一般教室', '2F', 80, '單槍投影機、講桌電腦、冷氣', '管理學院二樓南側大型一般教室。', 'https://pannellum.org/images/alma.jpg', 78.0, 88.0),
('217', '財金系研討室', '2F', 20, '分組討論桌椅、投影設備、白板', '財金系專用研討室。', 'https://pannellum.org/images/bma-1.jpg', 94.0, 77.0),
('215', '個案階梯教室', '2F', 100, '階梯型個案討論座位、單槍投影機、麥克風', '管理學院二樓東側個案階梯教室。', 'https://pannellum.org/images/cerro-toco-0.jpg', 94.0, 65.0),
('213', '個案教室', '2F', 50, '個案討論桌椅、單槍投影機、白板', '管理學院二樓東側個案教室。', 'https://pannellum.org/images/alma.jpg', 94.0, 52.0),
('212', '一般教室', '2F', 40, '單槍投影機、講桌電腦、冷氣', '財金系二樓一般教室。', 'https://pannellum.org/images/alma.jpg', 94.0, 42.0),
('210', '一般教室', '2F', 40, '單槍投影機、講桌電腦、冷氣', '經濟系二樓一般教室。', 'https://pannellum.org/images/alma.jpg', 94.0, 26.0),
('207', '一般教室', '2F', 40, '單槍投影機、講桌電腦、冷氣', '國企系二樓一般教室。', 'https://pannellum.org/images/alma.jpg', 79.0, 25.0),
('206', '一般教室', '2F', 40, '單槍投影機、講桌電腦、冷氣', '國企系二樓一般教室。', 'https://pannellum.org/images/alma.jpg', 72.0, 25.0),
('204', '一般教室', '2F', 40, '單槍投影機、講桌電腦、冷氣', '資管系二樓一般教室。', 'https://pannellum.org/images/alma.jpg', 72.0, 42.0),
('203', '一般教室', '2F', 40, '單槍投影機、講桌電腦、冷氣', '資管系二樓一般教室。', 'https://pannellum.org/images/alma.jpg', 79.0, 42.0),

-- ==================== 1F 空間 ====================
('115', '一般教室', '1F', 50, '單槍投影機、講桌電腦、冷氣', '管理學院一樓一般教室。', 'https://pannellum.org/images/alma.jpg', 94.5, 65.0),
('113', '一般教室', '1F', 50, '單槍投影機、講桌電腦、冷氣', '管理學院一樓一般教室。', 'https://pannellum.org/images/alma.jpg', 94.5, 53.0),
('112', '一般教室', '1F', 50, '單槍投影機、講桌電腦、冷氣', '管理學院一樓一般教室。', 'https://pannellum.org/images/alma.jpg', 94.5, 42.0),
('106', '人工智慧與物聯網實驗室', '1F', 50, '單槍投影機、講桌電腦、冷氣', '管理學院一樓一般教室。', 'https://pannellum.org/images/alma.jpg', 75.0, 32.0),

-- ==================== B1 空間 ====================
('B15', '未來教室', 'B1', 40, '互動式觸控大螢幕、移動式討論桌椅、視訊廣播設備', '管理學院地下一樓創新數位互動未來教室。', 'https://pannellum.org/images/cerro-toco-0.jpg', 94.5, 69.0),
('B11', '一般教室', 'B1', 100, '大型階梯座位、單槍投影機、麥克風系統', '管理學院地下一樓百人大型教室（袁頌西講堂）。', 'https://pannellum.org/images/alma.jpg', 94.5, 25.0);