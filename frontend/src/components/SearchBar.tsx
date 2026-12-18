import React, { useEffect, useMemo, useRef, useState } from "react";
import axios from "axios";
import {
  Search,
  BookOpen,
  Landmark,
  FileDiff,
  CheckCircle2,
  AlertCircle,
  Loader2,
  X,
  ExternalLink,
  FileText,
  Network,
  Download,
  FileSpreadsheet,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  Printer,
  SlidersHorizontal,
  RotateCcw,
  Layers,
  Calendar,
} from "lucide-react";
import {
  fetchDocumentDetail,
  lookupReferencedClause,
  searchLegalClauses,
} from "../api/client";
import type {
  ClauseLookupResponse,
  LegalDocument,
  LegalDocumentDetail,
  SearchResultItem,
} from "../types/legal";

interface SearchBarProps {
  documents: LegalDocument[];
  initialLoading?: boolean;
  onOpenInReader: (
    docId: number,
    articleNumber: number,
    clauseNumber: number
  ) => void;
  onOpenInDiff: (clause: SearchResultItem) => void;
}

const EXCLUDED_DOC_TYPES = new Set<string>([
  "Pháp lệnh",
  "Lệnh",
  "Sắc lệnh",
  "Nghị định thư",
  "Công ước",
  "Hiệp định",
  "Chương trình",
  "Văn bản liên quan",
  "Văn bản hợp nhất",
]);

const DEFAULT_ISSUING_BODIES: string[] = [
  "Quốc hội",
  "Ủy ban Thường vụ Quốc hội",
  "Chính phủ",
  "Thủ tướng Chính phủ",
  "Chủ tịch nước",
  "Hội đồng Thẩm phán Tòa án nhân dân tối cao",
  "Tòa án nhân dân tối cao",
  "Viện kiểm sát nhân dân tối cao",
  "Bộ Công an",
  "Bộ Tài chính",
  "Bộ Tư pháp",
  "Bộ Lao động - Thương binh và Xã hội",
  "Bộ Tài nguyên và Môi trường",
  "Bộ Xây dựng",
  "Bộ Giao thông vận tải",
  "Bộ Y tế",
  "Bộ Giáo dục và Đào tạo",
  "Bộ Công Thương",
  "Bộ Kế hoạch và Đầu tư",
  "Bộ Nội vụ",
  "Bộ Quốc phòng",
  "Bộ Thông tin và Truyền thông",
  "Ngân hàng Nhà nước Việt Nam",
  "Tổng cục Thuế",
  "Văn phòng Chính phủ",
];

const DEFAULT_DOC_TYPES: string[] = [
  "Hiến pháp",
  "Bộ luật",
  "Luật",
  "Nghị định",
  "Nghị quyết",
  "Nghị quyết liên tịch",
  "Quyết định",
  "Thông tư",
  "Thông tư liên tịch",
  "Thông tư liên bộ",
  "Chỉ thị",
  "Công văn",
];

const SINGLE_AUTHORITY_BY_DOC_TYPE: Record<string, string> = {
  "Hiến pháp": "Quốc hội",
  "Bộ luật": "Quốc hội",
  Luật: "Quốc hội",
  "Nghị định": "Chính phủ",
};

const DOC_TYPE_TO_ISSUING_BODIES: Record<string, string[]> = {
  "Hiến pháp": ["Quốc hội"],
  "Bộ luật": ["Quốc hội"],
  Luật: ["Quốc hội"],
  "Nghị định": ["Chính phủ"],
  "Nghị quyết": [
    "Quốc hội",
    "Ủy ban Thường vụ Quốc hội",
    "Chính phủ",
    "Hội đồng Thẩm phán Tòa án nhân dân tối cao",
  ],
  "Nghị quyết liên tịch": [
    "Ủy ban Thường vụ Quốc hội",
    "Chính phủ",
    "Đoàn Chủ tịch Ủy ban Trung ương Mặt trận Tổ quốc Việt Nam",
  ],
  "Quyết định": [
    "Chủ tịch nước",
    "Thủ tướng Chính phủ",
    "Tổng Kiểm toán nhà nước",
    "Tòa án nhân dân tối cao",
    "Viện kiểm sát nhân dân tối cao",
    "Ngân hàng Nhà nước Việt Nam",
    "Thanh tra Chính phủ",
    "Ủy ban Dân tộc",
    "Văn phòng Chính phủ",
    "Bảo hiểm Xã hội Việt Nam",
    "Tổng cục Hải quan",
    "Tổng cục Thuế",
    "Bộ Công an",
    "Bộ Tài chính",
    "Bộ Tư pháp",
    "Bộ Lao động - Thương binh và Xã hội",
    "Bộ Tài nguyên và Môi trường",
    "Bộ Nông nghiệp và Phát triển nông thôn",
    "Bộ Xây dựng",
    "Bộ Giao thông vận tải",
    "Bộ Y tế",
    "Bộ Giáo dục và Đào tạo",
    "Bộ Công Thương",
    "Bộ Kế hoạch và Đầu tư",
    "Bộ Nội vụ",
    "Bộ Quốc phòng",
    "Bộ Thông tin và Truyền thông",
    "Bộ Khoa học và Công nghệ",
    "Bộ Văn hóa, Thể thao và Du lịch",
    "Bộ Ngoại giao",
  ],
  "Thông tư": [
    "Tòa án nhân dân tối cao",
    "Viện kiểm sát nhân dân tối cao",
    "Tổng Kiểm toán nhà nước",
    "Bộ Tài chính",
    "Bộ Công an",
    "Bộ Tư pháp",
    "Bộ Lao động - Thương binh và Xã hội",
    "Bộ Tài nguyên và Môi trường",
    "Bộ Nông nghiệp và Phát triển nông thôn",
    "Bộ Nông nghiệp và Môi trường",
    "Bộ Xây dựng",
    "Bộ Giao thông vận tải",
    "Bộ Y tế",
    "Bộ Giáo dục và Đào tạo",
    "Bộ Công Thương",
    "Bộ Kế hoạch và Đầu tư",
    "Bộ Nội vụ",
    "Bộ Quốc phòng",
    "Bộ Thông tin và Truyền thông",
    "Bộ Khoa học và Công nghệ",
    "Bộ Văn hóa, Thể thao và Du lịch",
    "Bộ Ngoại giao",
    "Ngân hàng Nhà nước Việt Nam",
    "Thanh tra Chính phủ",
    "Ủy ban Dân tộc",
    "Văn phòng Chính phủ",
  ],
  "Thông tư liên tịch": [
    "Tòa án nhân dân tối cao",
    "Viện kiểm sát nhân dân tối cao",
    "Tổng Kiểm toán nhà nước",
    "Bộ Công an",
    "Bộ Tư pháp",
    "Bộ Quốc phòng",
    "Bộ Tài chính",
    "Bộ Nội vụ",
    "Bộ Lao động - Thương binh và Xã hội",
    "Bộ Y tế",
    "Bộ Giáo dục và Đào tạo",
    "Bộ Nông nghiệp và Phát triển nông thôn",
    "Bộ Tài nguyên và Môi trường",
    "Bộ Công Thương",
    "Bộ Giao thông vận tải",
    "Bộ Xây dựng",
    "Bộ Kế hoạch và Đầu tư",
    "Bộ Khoa học và Công nghệ",
    "Bộ Thông tin và Truyền thông",
    "Bộ Văn hóa, Thể thao và Du lịch",
    "Bộ Ngoại giao",
    "Thanh tra Chính phủ",
    "Ngân hàng Nhà nước Việt Nam",
    "Ủy ban Dân tộc",
    "Văn phòng Chính phủ",
  ],
  "Thông tư liên bộ": [
    "Bộ Tài chính",
    "Bộ Tư pháp",
    "Bộ Nội vụ",
    "Bộ Lao động - Thương binh và Xã hội",
    "Bộ Y tế",
    "Bộ Giáo dục và Đào tạo",
    "Bộ Xây dựng",
    "Bộ Giao thông vận tải",
    "Bộ Công Thương",
    "Bộ Nông nghiệp và Phát triển nông thôn",
    "Bộ Khoa học và Công nghệ",
    "Bộ Ngoại giao",
    "Ngân hàng Nhà nước Việt Nam",
    "Thanh tra Chính phủ",
    "Ủy ban Dân tộc",
    "Văn phòng Chính phủ",
  ],
  "Chỉ thị": [
    "Thủ tướng Chính phủ",
    "Tòa án nhân dân tối cao",
    "Viện kiểm sát nhân dân tối cao",
    "Bộ Tài chính",
    "Bộ Công an",
    "Bộ Quốc phòng",
    "Bộ Tư pháp",
    "Bộ Giáo dục và Đào tạo",
    "Bộ Y tế",
    "Bộ Công Thương",
    "Bộ Xây dựng",
    "Bộ Giao thông vận tải",
    "Bộ Nông nghiệp và Phát triển nông thôn",
    "Bộ Tài nguyên và Môi trường",
    "Bộ Khoa học và Công nghệ",
    "Bộ Nội vụ",
    "Bộ Thông tin và Truyền thông",
    "Bộ Văn hóa, Thể thao và Du lịch",
    "Bộ Ngoại giao",
    "Ngân hàng Nhà nước Việt Nam",
    "Thanh tra Chính phủ",
    "Ủy ban Dân tộc",
    "Văn phòng Chính phủ",
    "Bảo hiểm Xã hội Việt Nam",
    "Bộ Chính trị",
    "Ban Bí thư",
  ],
  "Công văn": [
    "Văn phòng Quốc hội",
    "Văn phòng Chủ tịch nước",
    "Văn phòng Chính phủ",
    "Thủ tướng Chính phủ",
    "Tòa án nhân dân tối cao",
    "Viện kiểm sát nhân dân tối cao",
    "Tổng Kiểm toán nhà nước",
    "Bộ Tài chính",
    "Tổng cục Thuế",
    "Tổng cục Hải quan",
    "Bộ Công an",
    "Bộ Tư pháp",
    "Bộ Nội vụ",
    "Bộ Lao động - Thương binh và Xã hội",
    "Bộ Xây dựng",
    "Bộ Tài nguyên và Môi trường",
    "Bộ Giao thông vận tải",
    "Bộ Y tế",
    "Bộ Giáo dục và Đào tạo",
    "Bộ Công Thương",
    "Bộ Nông nghiệp và Phát triển nông thôn",
    "Ngân hàng Nhà nước Việt Nam",
    "Bảo hiểm Xã hội Việt Nam",
  ],
};

const STRICT_AUTHORITY_DOC_TYPES = new Set<string>([
  "Hiến pháp",
  "Bộ luật",
  "Luật",
  "Nghị định",
  "Nghị quyết liên tịch",
]);

function normalizeToneVN(text: string): string {
  return text
    .replace(/Uỷ/g, "Ủy")
    .replace(/uỷ/g, "ủy")
    .replace(/Uỳ/g, "Ùy")
    .replace(/uỳ/g, "ùy")
    .replace(/Thuỷ/g, "Thủy")
    .replace(/thuỷ/g, "thủy")
    .replace(/Hoà/g, "Hòa")
    .replace(/hoà/g, "hòa")
    .replace(/Oà/g, "Òa")
    .replace(/oà/g, "òa");
}

function normalizeIssuingBodyLabel(raw: string): string | null {
  let s = normalizeToneVN(raw.trim().replace(/\s+/g, " "));
  if (!s) return null;

  // Bỏ tiền tố chức danh cá nhân cấp Bộ/Ngành khi ghép cơ quan
  for (const prefix of [
    "Bộ trưởng, Chủ nhiệm ",
    "Chánh án ",
    "Viện trưởng ",
    "Thống đốc ",
    "Bộ trưởng ",
    "Thủ trưởng ",
  ]) {
    if (s.startsWith(prefix)) {
      s = s.slice(prefix.length).trim();
      break;
    }
  }

  const lower = s.toLowerCase();
  if (
    lower === "hội đồng thẩm phán tand tối cao" ||
    lower === "hội đồng thẩm phán tòa án nhân dân tối cao"
  ) {
    return "Hội đồng Thẩm phán Tòa án nhân dân tối cao";
  }
  if (lower === "tand tối cao" || lower === "tòa án nhân dân tối cao") {
    return "Tòa án nhân dân tối cao";
  }
  if (lower === "vksnd tối cao" || lower === "viện kiểm sát nhân dân tối cao") {
    return "Viện kiểm sát nhân dân tối cao";
  }
  if (lower === "tổng kiểm toán nhà nước" || lower === "kiểm toán nhà nước") {
    return "Tổng Kiểm toán nhà nước";
  }
  if (lower === "ủy ban thường vụ quốc hội") {
    return "Ủy ban Thường vụ Quốc hội";
  }
  if (
    lower === "ủy ban trung ương mặt trận tổ quốc việt nam" ||
    lower === "đoàn chủ tịch ủy ban trung ương mặt trận tổ quốc việt nam" ||
    lower === "đoàn chủ tịch ủy ban trung ương mttq việt nam"
  ) {
    return "Đoàn Chủ tịch Ủy ban Trung ương Mặt trận Tổ quốc Việt Nam";
  }

  if (lower.startsWith("ct ubnd ")) {
    s = "Chủ tịch UBND " + s.slice("ct ubnd ".length).trim();
  } else if (lower.startsWith("chủ tịch ủy ban nhân dân ")) {
    s = "Chủ tịch UBND " + s.slice("chủ tịch ủy ban nhân dân ".length).trim();
  } else if (lower.startsWith("hội đồng nhân dân ")) {
    s = "HĐND " + s.slice("hội đồng nhân dân ".length).trim();
  } else if (lower.startsWith("ủy ban nhân dân ")) {
    s = "UBND " + s.slice("ủy ban nhân dân ".length).trim();
  }
  if (s.startsWith("UBND Tỉnh ")) s = "UBND tỉnh " + s.slice("UBND Tỉnh ".length);
  if (s.startsWith("HĐND Tỉnh ")) s = "HĐND tỉnh " + s.slice("HĐND Tỉnh ".length);
  if (s.startsWith("Chủ tịch UBND Tỉnh ")) {
    s = "Chủ tịch UBND tỉnh " + s.slice("Chủ tịch UBND Tỉnh ".length);
  }
  if (s.startsWith("UBND thành phố ")) {
    s = "UBND Thành phố " + s.slice("UBND thành phố ".length);
  }
  if (s.startsWith("HĐND thành phố ")) {
    s = "HĐND Thành phố " + s.slice("HĐND thành phố ".length);
  }
  if (s.startsWith("Chủ tịch UBND thành phố ")) {
    s = "Chủ tịch UBND Thành phố " + s.slice("Chủ tịch UBND thành phố ".length);
  }

  // Chỉ loại bỏ các chuỗi rác thực sự (giữ lại Cục, Vụ, Sở, Ban, Ngành, UBND/HĐND các cấp)
  const nl = s.toLowerCase();
  if (
    nl === "cơ quan nhà nước" ||
    nl === "trần công ngữ" ||
    nl === "ủy ban nhân dân" ||
    nl === "hội đồng nhân dân"
  ) {
    return null;
  }
  return s;
}

function isLocalIssuingBody(body: string): boolean {
  const bl = body.toLowerCase();
  return (
    bl.startsWith("ubnd ") ||
    bl.startsWith("chủ tịch ubnd ") ||
    bl.startsWith("hđnd ") ||
    bl.startsWith("sở ") ||
    bl.startsWith("chi cục ") ||
    bl.includes("ủy ban nhân dân") ||
    bl.includes("hội đồng nhân dân")
  );
}

function isBodyAllowedForDocType(body: string, docType: string): boolean {
  const bl = body.toLowerCase();
  const isLocalBody = isLocalIssuingBody(body);
  const strictList = DOC_TYPE_TO_ISSUING_BODIES[docType];
  const inWhitelist = strictList
    ? strictList.some((w) => w.toLowerCase() === bl)
    : false;

  if (STRICT_AUTHORITY_DOC_TYPES.has(docType)) {
    return inWhitelist;
  }
  if (docType === "Nghị quyết") {
    return (
      inWhitelist ||
      bl === "hội đồng bộ trưởng" ||
      bl === "hội đồng nhà nước" ||
      bl.startsWith("hđnd ") ||
      bl.includes("hội đồng nhân dân")
    );
  }
  if (docType === "Thông tư") {
    return (
      !isLocalBody &&
      !bl.startsWith("tổng cục ") &&
      !bl.startsWith("cục ") &&
      !bl.startsWith("vụ ") &&
      bl !== "thủ tướng chính phủ" &&
      bl !== "chính phủ" &&
      bl !== "quốc hội" &&
      (inWhitelist ||
        bl.startsWith("bộ ") ||
        bl.includes("tòa án nhân dân tối cao") ||
        bl.includes("viện kiểm sát nhân dân tối cao") ||
        bl.includes("kiểm toán nhà nước"))
    );
  }
  if (docType === "Thông tư liên tịch") {
    return (
      !isLocalBody &&
      !bl.startsWith("tổng cục ") &&
      !bl.startsWith("cục ") &&
      !bl.startsWith("vụ ") &&
      bl !== "thủ tướng chính phủ" &&
      bl !== "chính phủ" &&
      bl !== "quốc hội" &&
      (inWhitelist ||
        bl.startsWith("bộ ") ||
        bl.includes("tòa án nhân dân tối cao") ||
        bl.includes("viện kiểm sát nhân dân tối cao") ||
        bl.includes("kiểm toán nhà nước"))
    );
  }
  if (docType === "Thông tư liên bộ") {
    return (
      !isLocalBody &&
      !bl.startsWith("tổng cục ") &&
      !bl.startsWith("cục ") &&
      !bl.startsWith("vụ ") &&
      !bl.includes("tòa án nhân dân") &&
      !bl.includes("viện kiểm sát nhân dân") &&
      !bl.includes("kiểm toán nhà nước") &&
      (inWhitelist ||
        bl.startsWith("bộ ") ||
        bl.startsWith("ủy ban kế hoạch nhà nước"))
    );
  }
  if (docType === "Quyết định") {
    return (
      bl !== "quốc hội" &&
      bl !== "ủy ban thường vụ quốc hội" &&
      bl !== "chính phủ" &&
      !bl.startsWith("hđnd ") &&
      !bl.includes("hội đồng nhân dân") &&
      !bl.includes("mặt trận tổ quốc")
    );
  }
  if (docType === "Chỉ thị") {
    return (
      bl !== "quốc hội" &&
      bl !== "ủy ban thường vụ quốc hội" &&
      bl !== "chính phủ" &&
      bl !== "chủ tịch nước" &&
      !bl.includes("kiểm toán nhà nước") &&
      !bl.startsWith("hđnd ") &&
      !bl.includes("hội đồng nhân dân") &&
      !bl.includes("mặt trận tổ quốc")
    );
  }
  if (docType === "Công văn") {
    return true;
  }
  return inWhitelist;
}

const PROTECTED_COMMA_AGENCIES = [
  "Bộ Văn hóa, Thể thao và Du lịch",
  "Bộ Văn hóa, Thông tin và Thể thao",
  "Bộ Khoa học, Công nghệ và Môi trường",
  "Bộ Bưu chính, Viễn thông",
  "Ủy ban Dân số, Gia đình và Trẻ em",
];

function splitIssuingBodyList(raw: string): string[] {
  let work = normalizeToneVN(raw.replace(/\u00d0/g, "Đ").replace(/\u00f0/g, "đ"));
  const tokens: Array<[string, string]> = [];
  PROTECTED_COMMA_AGENCIES.forEach((ag, idx) => {
    const marker = `__AG_${idx}__`;
    const rx = new RegExp(ag.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"), "gi");
    if (rx.test(work)) {
      work = work.replace(rx, marker);
      tokens.push([marker, ag]);
    }
  });
  return work
    .split(",")
    .map((p) => {
      let item = p.trim();
      for (const [marker, ag] of tokens) {
        item = item.replace(marker, ag);
      }
      return item;
    })
    .filter(Boolean);
}

function sortIssuingBodiesList(bodies: Iterable<string>): string[] {
  const rank = (b: string): number => {
    const l = b.toLowerCase();
    if (l === "quốc hội") return 1;
    if (l === "ủy ban thường vụ quốc hội") return 2;
    if (l === "chủ tịch nước") return 3;
    if (l === "chính phủ") return 4;
    if (l === "thủ tướng chính phủ") return 5;
    if (l.includes("hội đồng thẩm phán") || l.includes("tòa án nhân dân tối cao")) return 6;
    if (l.includes("viện kiểm sát nhân dân tối cao")) return 7;
    if (l.includes("kiểm toán nhà nước")) return 8;
    if (l.includes("mặt trận tổ quốc")) return 9;
    if (l === "bộ chính trị" || l === "ban bí thư" || l.includes("ban chấp hành trung ương")) return 10;
    if (l.startsWith("văn phòng ")) return 11;
    if (l.startsWith("ubnd ") || l.startsWith("chủ tịch ubnd ") || l.startsWith("hđnd ") || l.startsWith("sở ")) return 50;
    return 20;
  };
  return Array.from(bodies).sort((a, b) => {
    const ra = rank(a);
    const rb = rank(b);
    if (ra !== rb) return ra - rb;
    return a.localeCompare(b, "vi");
  });
}

const VIETNAM_PROVINCES: string[] = [
  "Hà Nội",
  "Hồ Chí Minh",
  "Đà Nẵng",
  "Hải Phòng",
  "Cần Thơ",
  "Huế",
  "Bình Dương",
  "Đồng Nai",
  "Khánh Hòa",
  "Quảng Ninh",
  "Nghệ An",
  "Thanh Hóa",
  "Bắc Ninh",
  "Hải Dương",
  "Bà Rịa - Vũng Tàu",
  "Lâm Đồng",
  "An Giang",
  "Bến Tre",
  "Bình Định",
  "Bình Phước",
  "Bình Thuận",
  "Cà Mau",
  "Đắk Lắk",
  "Đồng Tháp",
  "Gia Lai",
  "Hà Nam",
  "Hà Tĩnh",
  "Hậu Giang",
  "Hòa Bình",
  "Hưng Yên",
  "Kiên Giang",
  "Kon Tum",
  "Lai Châu",
  "Lạng Sơn",
  "Lào Cai",
  "Long An",
  "Nam Định",
  "Ninh Bình",
  "Ninh Thuận",
  "Phú Thọ",
  "Phú Yên",
  "Quảng Bình",
  "Quảng Nam",
  "Quảng Ngãi",
  "Quảng Trị",
  "Sóc Trăng",
  "Sơn La",
  "Tây Ninh",
  "Thái Bình",
  "Thái Nguyên",
  "Tiền Giang",
  "Trà Vinh",
  "Tuyên Quang",
  "Vĩnh Long",
  "Vĩnh Phú",
  "Vĩnh Phúc",
  "Yên Bái",
];

const LEGAL_FIELD_SECTORS: string[] = [
  "Hình sự - An ninh trật tự",
  "Dân sự - Tổng hợp",
  "Hôn nhân - Gia đình",
  "Lao động - Tiền lương",
  "Đất đai - Nhà ở",
  "Giao thông - Vận tải",
  "Thuế - Tài chính",
  "Tài chính - Ngân hàng",
  "Doanh nghiệp - Đầu tư",
  "Bảo hiểm - Lao động",
  "Giáo dục - Đào tạo",
  "Y tế - Dược phẩm",
  "Công nghệ thông tin - Chuyển đổi số",
  "Xây dựng - Đô thị",
];

const QUICK_KEYWORD_SUGGESTIONS: string[] = [
  "hiếp dâm",
  "hôn nhân",
  "đất đai",
  "nồng độ cồn",
  "sa thải",
  "lừa đảo chiếm đoạt tài sản",
  "thuế thu nhập cá nhân",
  "nhà ở xã hội",
];

interface GroupedDocumentResult {
  document_id: number;
  doc_number: string;
  doc_title: string;
  doc_type: string;
  field_sector?: string | null;
  issuing_body?: string | null;
  signer_name?: string | null;
  signer_title?: string | null;
  status: string;
  issued_date?: string | null;
  effective_date: string;
  expiration_date?: string | null;
  gazette_number?: string | null;
  source_url?: string | null;
  doc_summary?: string | null;
  replaced_documents: string[];
  related_documents: string[];
  best_score: number;
  best_similarity: number;
  match_type: "hybrid" | "semantic" | "keyword";
  matched_clauses: SearchResultItem[];
}

type PopoverPlacement = "right" | "left" | "bottom" | "top";

interface AnchoredPopoverState {
  visible: boolean;
  loading: boolean;
  docNumber: string;
  articleNumber: number;
  clauseNumber: number | null;
  top: number;
  left: number;
  placement: PopoverPlacement;
  arrowOffset: number;
  data: ClauseLookupResponse | null;
  error: string | null;
}

function formatDateVN(isoDate?: string | null): string {
  if (!isoDate) return "—";
  const parts = String(isoDate).slice(0, 10).split("-");
  if (parts.length === 3) {
    return `${parts[2]}/${parts[1]}/${parts[0]}`;
  }
  return String(isoDate);
}

function formatFullDocumentHeading(
  docType: string,
  title: string,
  docNumber: string
): string {
  const cleanTitle = title.trim();
  const cleanNum = docNumber.trim();
  const lowerTitle = cleanTitle.toLowerCase();
  const lowerType = docType.trim().toLowerCase();

  let baseHeading = cleanTitle;
  if (!lowerTitle.startsWith(lowerType)) {
    baseHeading = `${docType} ${cleanTitle}`;
  }
  if (cleanNum && !baseHeading.toLowerCase().includes(cleanNum.toLowerCase())) {
    return `${baseHeading} (Số hiệu: ${cleanNum})`;
  }
  return baseHeading;
}

function escapeRegExp(str: string): string {
  return str.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

function extractHighlightTerms(rawQuery: string): string[] {
  const cleaned = rawQuery.trim().replace(/\s+/g, " ");
  if (!cleaned) return [];

  const tokens = cleaned
    .split(/\s+/)
    .map((w) => w.replace(/[^\p{L}\p{N}\-\/]/gu, "").trim())
    .filter((w) => w.length >= 2);

  if (tokens.length === 0) return [];
  if (tokens.length === 1) return [tokens[0]];

  const phrases = new Set<string>();
  phrases.add(tokens.join(" "));
  for (let i = 0; i < tokens.length - 1; i++) {
    phrases.add(`${tokens[i]} ${tokens[i + 1]}`);
  }
  return Array.from(phrases).sort((a, b) => b.length - a.length);
}

function highlightKeywordsInPlainText(
  text: string,
  rawQuery: string
): React.ReactNode {
  if (!rawQuery.trim() || !text) return text;
  const terms = extractHighlightTerms(rawQuery);
  if (terms.length === 0) return text;

  const pattern = new RegExp(
    `(?<![\\p{L}\\p{N}])(${terms.map(escapeRegExp).join("|")})(?![\\p{L}\\p{N}])`,
    "giu"
  );
  const exactTest = new RegExp(
    `^(?:${terms.map(escapeRegExp).join("|")})$`,
    "iu"
  );
  const segments = text.split(pattern);

  return segments.map((seg, i) =>
    exactTest.test(seg) ? (
      <mark
        key={i}
        className="bg-amber-300/45 text-[#082f49] dark:text-amber-200 px-1.5 py-0.5 rounded font-bold border border-amber-500/50"
      >
        {seg}
      </mark>
    ) : (
      <React.Fragment key={i}>{seg}</React.Fragment>
    )
  );
}

function highlightKeywordsInHtml(htmlContent: string, rawQuery: string): string {
  if (!rawQuery.trim() || !htmlContent) return htmlContent;
  const terms = extractHighlightTerms(rawQuery);
  if (terms.length === 0) return htmlContent;

  const wordRegex = new RegExp(
    `(?<![\\p{L}\\p{N}])(${terms.map(escapeRegExp).join("|")})(?![\\p{L}\\p{N}])`,
    "giu"
  );
  return htmlContent
    .split(/(<[^>]+>)/g)
    .map((chunk) => {
      if (chunk.startsWith("<")) return chunk;
      return chunk.replace(
        wordRegex,
        '<mark class="bg-amber-300/45 text-[#082f49] dark:text-amber-200 px-1 py-0.5 rounded font-bold border border-amber-500/50">$1</mark>'
      );
    })
    .join("");
}

function getDocumentSignerDisplay(doc: {
  signer_name?: string | null;
  signer_title?: string | null;
  doc_type?: string | null;
  issuing_body?: string | null;
}): string {
  const sName = (doc.signer_name || "").trim();
  if (sName) return sName;
  const sTitle = (doc.signer_title || "").trim();
  if (sTitle) return sTitle;
  const dt = (doc.doc_type || "").toLowerCase();
  if (dt === "luật" || dt === "bộ luật" || dt === "hiến pháp") {
    return "Chủ tịch Quốc hội";
  }
  if (dt === "nghị định") {
    return "Thủ tướng Chính phủ";
  }
  return doc.issuing_body || "Cơ quan ban hành";
}

interface TopicPredictionRule {
  topicSector: string;
  triggerTerms: string[];
  suggestedQueries: string[];
  titleKeywords: string[];
}

const TOPIC_PREDICTION_RULES: TopicPredictionRule[] = [
  {
    topicSector: "Lao động - Tiền lương",
    triggerTerms: [
      "sa thải",
      "kỷ luật lao động",
      "lao động",
      "hợp đồng lao động",
      "thử việc",
      "tiền lương",
      "nợ lương",
      "nghỉ việc",
      "đơn phương chấm dứt",
      "thai sản",
      "làm thêm giờ",
    ],
    suggestedQueries: [
      "sa thải",
      "Hình thức xử lý kỷ luật sa thải",
      "Đơn phương chấm dứt hợp đồng lao động",
      "Thời gian thử việc và tiền lương thử việc",
    ],
    titleKeywords: [
      "lao động",
      "tiền lương",
      "việc làm",
      "viên chức",
      "công chức",
      "bảo hiểm xã hội",
    ],
  },
  {
    topicSector: "Hình sự - An ninh trật tự",
    triggerTerms: [
      "hiếp dâm",
      "cưỡng dâm",
      "dâm ô",
      "giết người",
      "lừa đảo",
      "chiếm đoạt tài sản",
      "trộm cắp",
      "cướp tài sản",
      "ma túy",
      "đánh bạc",
      "tham nhũng",
      "hình sự",
    ],
    suggestedQueries: [
      "hiếp dâm",
      "lừa đảo chiếm đoạt tài sản",
      "Tội phạm về ma túy",
      "Tội cố ý gây thương tích",
    ],
    titleKeywords: ["hình sự", "ma túy", "an ninh", "tội phạm", "phòng, chống"],
  },
  {
    topicSector: "Giao thông - Vận tải",
    triggerTerms: [
      "nồng độ cồn",
      "vượt đèn đỏ",
      "giao thông",
      "giấy phép lái xe",
      "bằng lái",
      "quá tốc độ",
      "đi ngược chiều",
      "xe ô tô",
      "xe máy",
    ],
    suggestedQueries: [
      "nồng độ cồn",
      "Xử phạt xe ô tô và xe máy vượt đèn đỏ",
      "Trừ điểm giấy phép lái xe",
    ],
    titleKeywords: [
      "giao thông",
      "đường bộ",
      "phương tiện",
      "lái xe",
      "168/2024/nđ-cp",
    ],
  },
  {
    topicSector: "Hôn nhân - Gia đình",
    triggerTerms: [
      "hôn nhân",
      "ly hôn",
      "kết hôn",
      "ngoại tình",
      "một vợ một chồng",
      "quyền nuôi con",
      "chia tài sản",
      "cấp dưỡng",
    ],
    suggestedQueries: [
      "hôn nhân",
      "Ly hôn và giải quyết quyền nuôi con",
      "Chia tài sản chung của vợ chồng khi ly hôn",
      "Vi phạm chế độ một vợ một chồng",
    ],
    titleKeywords: ["hôn nhân", "gia đình", "dân sự", "trẻ em", "con nuôi"],
  },
  {
    topicSector: "Đất đai - Nhà ở",
    triggerTerms: [
      "đất đai",
      "nhà ở xã hội",
      "sổ đỏ",
      "thu hồi đất",
      "giấy chứng nhận quyền sử dụng đất",
      "nhà ở",
      "chung cư",
      "bất động sản",
    ],
    suggestedQueries: [
      "đất đai",
      "nhà ở xã hội",
      "Thu hồi đất và bồi thường hỗ trợ tái định cư",
      "Cấp giấy chứng nhận quyền sử dụng đất",
    ],
    titleKeywords: ["đất đai", "nhà ở", "bất động sản", "xây dựng", "quy hoạch"],
  },
  {
    topicSector: "Thuế - Tài chính",
    triggerTerms: [
      "thuế thu nhập cá nhân",
      "thuế",
      "hoàn thuế",
      "giảm trừ gia cảnh",
      "hóa đơn",
      "kế toán",
      "ngân sách",
    ],
    suggestedQueries: [
      "thuế thu nhập cá nhân",
      "Mức giảm trừ gia cảnh thuế thu nhập cá nhân",
      "Quy định về hóa đơn chứng từ điện tử",
    ],
    titleKeywords: ["thuế", "tài chính", "hóa đơn", "kế toán", "ngân sách"],
  },
];

function detectFrontendLegalTopic(input: string): TopicPredictionRule | null {
  const q = input.trim().toLowerCase();
  if (q.length < 2) return null;
  for (const rule of TOPIC_PREDICTION_RULES) {
    if (rule.triggerTerms.some((t) => t.includes(q) || q.includes(t))) {
      return rule;
    }
  }
  return null;
}

function computeAnchoredPopoverPosition(rect: DOMRect): {
  top: number;
  left: number;
  placement: PopoverPlacement;
  arrowOffset: number;
} {
  const POPOVER_W = 380;
  const POPOVER_H = 290;
  const GAP = 14;
  const vw = window.innerWidth;
  const vh = window.innerHeight;

  const targetCenterY = rect.top + rect.height / 2;
  const targetCenterX = rect.left + rect.width / 2;

  if (vw - rect.right >= POPOVER_W + GAP + 16) {
    const left = rect.right + GAP;
    const top = Math.min(
      vh - POPOVER_H - 16,
      Math.max(16, targetCenterY - 64)
    );
    const arrowOffset = Math.min(
      POPOVER_H - 28,
      Math.max(24, targetCenterY - top)
    );
    return { top, left, placement: "right", arrowOffset };
  }

  if (rect.left >= POPOVER_W + GAP + 16) {
    const left = rect.left - POPOVER_W - GAP;
    const top = Math.min(
      vh - POPOVER_H - 16,
      Math.max(16, targetCenterY - 64)
    );
    const arrowOffset = Math.min(
      POPOVER_H - 28,
      Math.max(24, targetCenterY - top)
    );
    return { top, left, placement: "left", arrowOffset };
  }

  const left = Math.min(
    vw - POPOVER_W - 16,
    Math.max(16, targetCenterX - POPOVER_W / 2)
  );
  const arrowOffset = Math.min(
    POPOVER_W - 28,
    Math.max(24, targetCenterX - left)
  );

  if (vh - rect.bottom >= POPOVER_H + GAP || rect.top < POPOVER_H + GAP) {
    const top = Math.min(vh - POPOVER_H - 12, rect.bottom + GAP);
    return { top, left, placement: "bottom", arrowOffset };
  }
  const top = Math.max(12, rect.top - POPOVER_H - GAP);
  return { top, left, placement: "top", arrowOffset };
}

export const SearchBar: React.FC<SearchBarProps> = ({
  documents,
  initialLoading = false,
  onOpenInReader,
  onOpenInDiff,
}) => {
  const [query, setQuery] = useState<string>("");
  const [showPredictions, setShowPredictions] = useState<boolean>(false);
  const [searchIn, setSearchIn] = useState<
    "all" | "content" | "title" | "doc_number"
  >("all");
  const [matchMode, setMatchMode] = useState<
    "contains_words" | "exact_phrase" | "ai_hybrid"
  >("contains_words");
  const [sortBy, setSortBy] = useState<
    "relevance" | "issued_desc" | "issued_asc" | "effective_desc"
  >("relevance");
  const [viewMode, setViewMode] = useState<"documents" | "clauses">(
    "documents"
  );
  const [showAdvancedSearch, setShowAdvancedSearch] = useState<boolean>(false);
  const [activeDateTab, setActiveDateTab] = useState<
    "issued" | "effective" | "expired"
  >("issued");

  // Bộ lọc đa chọn (đồng bộ giữa Cột lọc nhanh bên trái & Bộ lọc nâng cao)
  const [selectedDocTypes, setSelectedDocTypes] = useState<string[]>([]);
  const [selectedIssuingBodies, setSelectedIssuingBodies] = useState<string[]>(
    []
  );
  const [selectedStatuses, setSelectedStatuses] = useState<string[]>([]);
  const [selectedFieldSector, setSelectedFieldSector] = useState<string>("");
  const [dbLevel, setDbLevel] = useState<"all" | "central" | "local">("all");
  const [selectedProvince, setSelectedProvince] = useState<string>("");

  const [typeFilterSearch, setTypeFilterSearch] = useState<string>("");
  const [bodyFilterSearch, setBodyFilterSearch] = useState<string>("");
  const [openFilterSections, setOpenFilterSections] = useState<{
    type: boolean;
    body: boolean;
    status: boolean;
  }>({
    type: true,
    body: true,
    status: true,
  });

  const [issuedDateFrom, setIssuedDateFrom] = useState<string>("");
  const [issuedDateTo, setIssuedDateTo] = useState<string>("");
  const [effectiveDateFrom, setEffectiveDateFrom] = useState<string>("");
  const [effectiveDateTo, setEffectiveDateTo] = useState<string>("");
  const [expiredDateFrom, setExpiredDateFrom] = useState<string>("");
  const [expiredDateTo, setExpiredDateTo] = useState<string>("");

  const [results, setResults] = useState<SearchResultItem[]>([]);
  const [searchedQuery, setSearchedQuery] = useState<string>("");
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  const [currentPage, setCurrentPage] = useState<number>(1);
  const pageSize = 10;
  const [expandedDocIds, setExpandedDocIds] = useState<Record<number, boolean>>(
    {}
  );

  const [luocDoDoc, setLuocDoDoc] = useState<GroupedDocumentResult | null>(
    null
  );
  const [pdfModalState, setPdfModalState] = useState<{
    open: boolean;
    loading: boolean;
    doc: GroupedDocumentResult | null;
    detail: LegalDocumentDetail | null;
  }>({
    open: false,
    loading: false,
    doc: null,
    detail: null,
  });

  const activeRefElementRef = useRef<HTMLElement | null>(null);
  const popoverRef = useRef<HTMLDivElement | null>(null);
  const autoLockedBodyRef = useRef<string | null>(null);
  const [floatingRef, setFloatingRef] = useState<AnchoredPopoverState>({
    visible: false,
    loading: false,
    docNumber: "",
    articleNumber: 0,
    clauseNumber: null,
    top: 0,
    left: 0,
    placement: "right",
    arrowOffset: 36,
    data: null,
    error: null,
  });

  const closeFloatingRef = () => {
    if (activeRefElementRef.current) {
      activeRefElementRef.current.classList.remove("legal-ref-active");
      activeRefElementRef.current = null;
    }
    setFloatingRef((prev) => ({ ...prev, visible: false }));
  };

  useEffect(() => {
    if (!floatingRef.visible) return;
    const handleScrollOrResize = () => {
      const el = activeRefElementRef.current;
      if (!el) return;
      const rect = el.getBoundingClientRect();
      if (rect.bottom < 0 || rect.top > window.innerHeight) {
        closeFloatingRef();
        return;
      }
      const pos = computeAnchoredPopoverPosition(rect);
      setFloatingRef((prev) => ({
        ...prev,
        top: pos.top,
        left: pos.left,
        placement: pos.placement,
        arrowOffset: pos.arrowOffset,
      }));
    };
    const handleOutsideMouseDown = (ev: MouseEvent) => {
      const target = ev.target as HTMLElement | null;
      if (!target) return;
      if (popoverRef.current && popoverRef.current.contains(target)) return;
      if (target.closest(".legal-ref")) return;
      closeFloatingRef();
    };
    const handleKeyDown = (ev: KeyboardEvent) => {
      if (ev.key === "Escape") closeFloatingRef();
    };
    window.addEventListener("scroll", handleScrollOrResize, true);
    window.addEventListener("resize", handleScrollOrResize);
    document.addEventListener("mousedown", handleOutsideMouseDown);
    document.addEventListener("keydown", handleKeyDown);
    return () => {
      window.removeEventListener("scroll", handleScrollOrResize, true);
      window.removeEventListener("resize", handleScrollOrResize);
      document.removeEventListener("mousedown", handleOutsideMouseDown);
      document.removeEventListener("keydown", handleKeyDown);
    };
  }, [floatingRef.visible]);

  const visibleDocuments = useMemo(
    () =>
      documents.filter(
        (d) => !EXCLUDED_DOC_TYPES.has((d.doc_type || "").trim())
      ),
    [documents]
  );

  const allDocTypes = useMemo(() => {
    const set = new Set<string>(DEFAULT_DOC_TYPES);
    for (const d of visibleDocuments) {
      const dt = (d.doc_type || "").trim();
      if (dt && !EXCLUDED_DOC_TYPES.has(dt)) {
        set.add(dt);
      }
    }
    return Array.from(set);
  }, [visibleDocuments]);

  const allFieldSectors = useMemo(() => {
    const set = new Set<string>(LEGAL_FIELD_SECTORS);
    for (const d of visibleDocuments) {
      const sec = (d.field_sector || "").trim();
      if (sec) set.add(sec);
    }
    return Array.from(set);
  }, [visibleDocuments]);

  const allIssuingBodies = useMemo(() => {
    if (visibleDocuments.length === 0) {
      return sortIssuingBodiesList(new Set<string>(DEFAULT_ISSUING_BODIES));
    }
    const rawBodies = new Set<string>();
    for (const d of visibleDocuments) {
      if (d.issuing_body) rawBodies.add(d.issuing_body);
    }
    const set = new Set<string>();
    for (const raw of rawBodies) {
      for (const p of splitIssuingBodyList(raw)) {
        const norm = normalizeIssuingBodyLabel(p);
        if (norm) set.add(norm);
      }
    }
    return sortIssuingBodiesList(set);
  }, [visibleDocuments]);

  const lockedIssuingBody = useMemo<string | null>(() => {
    if (selectedDocTypes.length === 0) return null;
    const authorities = new Set<string>();
    for (const dt of selectedDocTypes) {
      const fixed = SINGLE_AUTHORITY_BY_DOC_TYPE[dt];
      if (!fixed) return null;
      authorities.add(fixed);
    }
    return authorities.size === 1 ? Array.from(authorities)[0] : null;
  }, [selectedDocTypes]);

  const availableIssuingBodies = useMemo(() => {
    const baseList = (() => {
      if (selectedDocTypes.length === 0) return allIssuingBodies;
      const allowedSet = new Set<string>();
      const targetDocTypesLower = new Set(
        selectedDocTypes.map((dt) => dt.trim().toLowerCase())
      );
      const rawPairs = new Map<string, Set<string>>();
      for (const d of visibleDocuments) {
        if (!d.doc_type || !d.issuing_body) continue;
        const dtLower = d.doc_type.trim().toLowerCase();
        if (!targetDocTypesLower.has(dtLower)) continue;
        let bucket = rawPairs.get(dtLower);
        if (!bucket) {
          bucket = new Set<string>();
          rawPairs.set(dtLower, bucket);
        }
        bucket.add(d.issuing_body);
      }

      for (const dt of selectedDocTypes) {
        for (const b of DOC_TYPE_TO_ISSUING_BODIES[dt] || []) {
          allowedSet.add(b);
        }
        const bucket = rawPairs.get(dt.trim().toLowerCase());
        if (bucket) {
          for (const rawBody of bucket) {
            for (const part of splitIssuingBodyList(rawBody)) {
              const norm = normalizeIssuingBodyLabel(part);
              if (norm && isBodyAllowedForDocType(norm, dt)) {
                allowedSet.add(norm);
              }
            }
          }
        }
      }
      return allowedSet.size > 0
        ? sortIssuingBodiesList(allowedSet)
        : allIssuingBodies;
    })();

    return baseList.filter((body) => {
      const local = isLocalIssuingBody(body);
      if (dbLevel === "central" && local) return false;
      if (dbLevel === "local" && !local) return false;
      if (selectedProvince) {
        const provKey = selectedProvince
          .replace(/^TP\.\s*/i, "")
          .toLowerCase();
        if (!body.toLowerCase().includes(provKey)) return false;
      }
      return true;
    });
  }, [
    selectedDocTypes,
    allIssuingBodies,
    visibleDocuments,
    dbLevel,
    selectedProvince,
  ]);

  const groupedAvailableBodies = useMemo(() => {
    const central: string[] = [];
    const local: string[] = [];
    for (const b of availableIssuingBodies) {
      if (isLocalIssuingBody(b)) local.push(b);
      else central.push(b);
    }
    return { central, local };
  }, [availableIssuingBodies]);

  useEffect(() => {
    if (lockedIssuingBody) {
      autoLockedBodyRef.current = lockedIssuingBody;
      if (dbLevel === "local") setDbLevel("all");
      if (selectedProvince) setSelectedProvince("");
      setSelectedIssuingBodies((prev) =>
        prev.length === 1 && prev[0] === lockedIssuingBody
          ? prev
          : [lockedIssuingBody]
      );
      return;
    }

    const prevAuto = autoLockedBodyRef.current;
    if (prevAuto) {
      autoLockedBodyRef.current = null;
      setSelectedIssuingBodies((prev) =>
        prev.length === 1 && prev[0] === prevAuto ? [] : prev
      );
      return;
    }

    if (
      selectedDocTypes.length === 0 &&
      dbLevel === "all" &&
      !selectedProvince
    ) {
      return;
    }
    setSelectedIssuingBodies((prev) => {
      const filtered = prev.filter((b) =>
        availableIssuingBodies.some(
          (allowed) => allowed.toLowerCase() === b.toLowerCase()
        )
      );
      return filtered.length === prev.length ? prev : filtered;
    });
  }, [
    lockedIssuingBody,
    selectedDocTypes,
    dbLevel,
    selectedProvince,
    availableIssuingBodies,
  ]);

  const executeSearch = async (searchText: string) => {
    const trimmed = searchText.trim();
    if (!trimmed) {
      setSearchedQuery("");
      setResults([]);
      setCurrentPage(1);
      return;
    }

    setLoading(true);
    setError(null);
    try {
      const response = await searchLegalClauses({
        q: trimmed,
        doc_type:
          selectedDocTypes.length > 0 ? selectedDocTypes.join(",") : undefined,
        issuing_body:
          selectedIssuingBodies.length > 0
            ? selectedIssuingBodies.join(",")
            : undefined,
        status:
          selectedStatuses.length > 0 ? selectedStatuses.join(",") : undefined,
        field_sector: selectedFieldSector || undefined,
        db_level: dbLevel !== "all" ? dbLevel : undefined,
        province: selectedProvince || undefined,
        issued_from: issuedDateFrom || undefined,
        issued_to: issuedDateTo || undefined,
        effective_from: effectiveDateFrom || undefined,
        effective_to: effectiveDateTo || undefined,
        expired_from: expiredDateFrom || undefined,
        expired_to: expiredDateTo || undefined,
        search_in: searchIn,
        match_mode: matchMode,
        sort_by: sortBy,
        limit: 120,
      });
      setResults(response.results);
      setSearchedQuery(response.query);
      setCurrentPage(1);
    } catch (err: unknown) {
      const backendDetail =
        axios.isAxiosError(err) && err.response?.data?.detail
          ? String(err.response.data.detail)
          : err instanceof Error
          ? err.message
          : "Không thể kết nối tới máy chủ tìm kiếm.";
      setError(`Lỗi tra cứu: ${backendDetail}`);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (query.trim()) {
      void executeSearch(query);
    } else {
      setCurrentPage(1);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [
    selectedDocTypes,
    selectedIssuingBodies,
    selectedStatuses,
    selectedFieldSector,
    dbLevel,
    selectedProvince,
    issuedDateFrom,
    issuedDateTo,
    effectiveDateFrom,
    effectiveDateTo,
    expiredDateFrom,
    expiredDateTo,
    searchIn,
    matchMode,
    sortBy,
  ]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setShowPredictions(false);
    if (query.trim()) {
      void executeSearch(query);
    } else {
      setCurrentPage(1);
    }
  };

  const handleClearFilters = () => {
    setSelectedDocTypes([]);
    setSelectedIssuingBodies([]);
    setSelectedStatuses([]);
    setSelectedFieldSector("");
    setDbLevel("all");
    setSelectedProvince("");
    setIssuedDateFrom("");
    setIssuedDateTo("");
    setEffectiveDateFrom("");
    setEffectiveDateTo("");
    setExpiredDateFrom("");
    setExpiredDateTo("");
    setTypeFilterSearch("");
    setBodyFilterSearch("");
    setCurrentPage(1);
  };

  const toggleCheckbox = (
    value: string,
    currentList: string[],
    setter: React.Dispatch<React.SetStateAction<string[]>>
  ) => {
    if (currentList.includes(value)) {
      setter(currentList.filter((item) => item !== value));
    } else {
      setter([...currentList, value]);
    }
    setCurrentPage(1);
  };

  const handleResetAll = () => {
    setQuery("");
    setSearchedQuery("");
    setResults([]);
    handleClearFilters();
  };

  const isUpcomingDocument = (
    status?: string | null,
    effectiveDate?: string | null
  ): boolean => {
    const stLower = (status || "").toLowerCase();
    if (
      stLower.includes("chưa có hiệu lực") ||
      stLower.includes("sắp có hiệu lực")
    ) {
      return true;
    }
    if (effectiveDate) {
      const todayIso = new Date().toISOString().slice(0, 10);
      if (String(effectiveDate).slice(0, 10) > todayIso) {
        return true;
      }
    }
    return false;
  };

  const upcomingDocumentsCount = useMemo(
    () =>
      visibleDocuments.filter((d) =>
        isUpcomingDocument(d.status, d.effective_date)
      ).length,
    [visibleDocuments]
  );

  const activeFiltersCount = useMemo(() => {
    let count =
      selectedDocTypes.length +
      selectedIssuingBodies.length +
      selectedStatuses.length;
    if (selectedFieldSector) count++;
    if (dbLevel !== "all") count++;
    if (selectedProvince) count++;
    if (issuedDateFrom || issuedDateTo) count++;
    if (effectiveDateFrom || effectiveDateTo) count++;
    if (expiredDateFrom || expiredDateTo) count++;
    return count;
  }, [
    selectedDocTypes,
    selectedIssuingBodies,
    selectedStatuses,
    selectedFieldSector,
    dbLevel,
    selectedProvince,
    issuedDateFrom,
    issuedDateTo,
    effectiveDateFrom,
    effectiveDateTo,
    expiredDateFrom,
    expiredDateTo,
  ]);

  const matchesDocumentFilters = (item: {
    doc_type: string;
    issuing_body?: string | null;
    field_sector?: string | null;
    status: string;
    issued_date?: string | null;
    effective_date?: string | null;
    expiration_date?: string | null;
  }): boolean => {
    if (EXCLUDED_DOC_TYPES.has((item.doc_type || "").trim())) return false;
    if (
      selectedDocTypes.length > 0 &&
      !selectedDocTypes.includes(item.doc_type)
    ) {
      return false;
    }

    if (selectedIssuingBodies.length > 0) {
      const docBodyParts = splitIssuingBodyList(item.issuing_body || "")
        .map((p) => normalizeIssuingBodyLabel(p) || normalizeToneVN(p.trim()))
        .filter(Boolean)
        .map((p) => p.toLowerCase());
      const ambiguousExactOnly = new Set([
        "chính phủ",
        "quốc hội",
        "chủ tịch nước",
        "ủy ban nhân dân",
        "hội đồng nhân dân",
      ]);
      const hit = selectedIssuingBodies.some((b) => {
        const targetLower = (
          normalizeIssuingBodyLabel(b) || normalizeToneVN(b)
        ).toLowerCase();
        return docBodyParts.some((part) =>
          ambiguousExactOnly.has(targetLower)
            ? part === targetLower
            : part === targetLower || part.includes(targetLower)
        );
      });
      if (!hit) return false;
    }

    if (selectedStatuses.length > 0) {
      const stLower = (item.status || "").toLowerCase();
      const isUpcoming = isUpcomingDocument(item.status, item.effective_date);
      const hit = selectedStatuses.some((s) => {
        const sLower = s.toLowerCase();
        if (
          sLower.includes("chưa có hiệu lực") ||
          sLower.includes("sắp có hiệu lực")
        ) {
          return isUpcoming;
        }
        return stLower.includes(sLower);
      });
      if (!hit) return false;
    }

    if (selectedFieldSector) {
      const secLower = (item.field_sector || "").toLowerCase();
      if (!secLower.includes(selectedFieldSector.toLowerCase())) return false;
    }

    if (dbLevel === "central") {
      const bodyLower = (item.issuing_body || "").toLowerCase();
      if (
        bodyLower.includes("ủy ban nhân dân") ||
        bodyLower.includes("hội đồng nhân dân") ||
        bodyLower.includes("ubnd") ||
        bodyLower.includes("hđnd")
      ) {
        return false;
      }
    } else if (dbLevel === "local") {
      const bodyLower = (item.issuing_body || "").toLowerCase();
      if (
        !bodyLower.includes("ủy ban nhân dân") &&
        !bodyLower.includes("hội đồng nhân dân") &&
        !bodyLower.includes("ubnd") &&
        !bodyLower.includes("hđnd") &&
        !bodyLower.includes("tỉnh") &&
        !bodyLower.includes("thành phố")
      ) {
        return false;
      }
    }

    if (selectedProvince) {
      const bodyLower = (item.issuing_body || "").toLowerCase();
      if (!bodyLower.includes(selectedProvince.toLowerCase())) return false;
    }

    const issuedIso = item.issued_date
      ? String(item.issued_date).slice(0, 10)
      : "";
    if (issuedDateFrom && (!issuedIso || issuedIso < issuedDateFrom))
      return false;
    if (issuedDateTo && (!issuedIso || issuedIso > issuedDateTo)) return false;

    const effectiveIso = item.effective_date
      ? String(item.effective_date).slice(0, 10)
      : "";
    if (effectiveDateFrom && (!effectiveIso || effectiveIso < effectiveDateFrom))
      return false;
    if (effectiveDateTo && (!effectiveIso || effectiveIso > effectiveDateTo))
      return false;

    const expiredIso = item.expiration_date
      ? String(item.expiration_date).slice(0, 10)
      : "";
    if (expiredDateFrom && (!expiredIso || expiredIso < expiredDateFrom))
      return false;
    if (expiredDateTo && (!expiredIso || expiredIso > expiredDateTo))
      return false;

    return true;
  };

  const filteredClauses = useMemo(
    () => results.filter((item) => matchesDocumentFilters(item)),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [
      results,
      selectedDocTypes,
      selectedIssuingBodies,
      selectedStatuses,
      selectedFieldSector,
      dbLevel,
      selectedProvince,
      issuedDateFrom,
      issuedDateTo,
      effectiveDateFrom,
      effectiveDateTo,
      expiredDateFrom,
      expiredDateTo,
    ]
  );

  const groupedDocuments = useMemo<GroupedDocumentResult[]>(() => {
    const docMetaById = new Map<number, LegalDocument>();
    for (const d of visibleDocuments) {
      docMetaById.set(d.id, d);
    }

    if (!searchedQuery.trim()) {
      const list: GroupedDocumentResult[] = visibleDocuments
        .filter((d) => matchesDocumentFilters(d))
        .map((d) => ({
          document_id: d.id,
          doc_number: d.doc_number,
          doc_title: d.title,
          doc_type: d.doc_type,
          field_sector: d.field_sector,
          issuing_body: d.issuing_body,
          signer_name: d.signer_name,
          signer_title: d.signer_title,
          status: d.status,
          issued_date: d.issued_date,
          effective_date: d.effective_date,
          expiration_date: d.expiration_date ?? null,
          gazette_number: d.gazette_number ?? null,
          source_url: d.source_url ?? null,
          doc_summary: d.summary ?? null,
          replaced_documents: d.replaced_documents ?? [],
          related_documents: d.related_documents ?? [],
          best_score: 1,
          best_similarity: 1,
          match_type: "keyword",
          matched_clauses: [],
        }));

      if (sortBy === "issued_asc") {
        list.sort((a, b) =>
          String(a.issued_date || "").localeCompare(String(b.issued_date || ""))
        );
      } else if (sortBy === "effective_desc") {
        list.sort((a, b) =>
          String(b.effective_date || "").localeCompare(
            String(a.effective_date || "")
          )
        );
      } else {
        list.sort((a, b) =>
          String(b.issued_date || "").localeCompare(String(a.issued_date || ""))
        );
      }
      return list;
    }

    const map = new Map<number, GroupedDocumentResult>();
    for (const item of filteredClauses) {
      const existing = map.get(item.document_id);
      const fallbackDoc = docMetaById.get(item.document_id);
      if (!existing) {
        map.set(item.document_id, {
          document_id: item.document_id,
          doc_number: item.doc_number,
          doc_title: item.doc_title,
          doc_type: item.doc_type,
          field_sector: item.field_sector ?? fallbackDoc?.field_sector,
          issuing_body: item.issuing_body ?? fallbackDoc?.issuing_body,
          signer_name: item.signer_name ?? fallbackDoc?.signer_name,
          signer_title: item.signer_title ?? fallbackDoc?.signer_title,
          status: item.status,
          issued_date: item.issued_date ?? fallbackDoc?.issued_date ?? null,
          effective_date: item.effective_date,
          expiration_date:
            item.expiration_date ?? fallbackDoc?.expiration_date ?? null,
          gazette_number:
            item.gazette_number ?? fallbackDoc?.gazette_number ?? null,
          source_url: item.source_url ?? fallbackDoc?.source_url ?? null,
          doc_summary: item.doc_summary ?? fallbackDoc?.summary ?? null,
          replaced_documents:
            item.replaced_documents ?? fallbackDoc?.replaced_documents ?? [],
          related_documents:
            item.related_documents ?? fallbackDoc?.related_documents ?? [],
          best_score: item.rrf_score,
          best_similarity: item.vector_similarity,
          match_type: item.match_type,
          matched_clauses: [item],
        });
      } else {
        existing.matched_clauses.push(item);
        if (item.rrf_score > existing.best_score) {
          existing.best_score = item.rrf_score;
        }
        if (item.vector_similarity > existing.best_similarity) {
          existing.best_similarity = item.vector_similarity;
        }
      }
    }

    return Array.from(map.values());
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [visibleDocuments, filteredClauses, searchedQuery, sortBy, selectedDocTypes, selectedIssuingBodies, selectedStatuses, selectedFieldSector, dbLevel, selectedProvince, issuedDateFrom, issuedDateTo, effectiveDateFrom, effectiveDateTo, expiredDateFrom, expiredDateTo]);

  const totalItemsCount =
    viewMode === "documents"
      ? groupedDocuments.length
      : filteredClauses.length;
  const totalPages = Math.max(1, Math.ceil(totalItemsCount / pageSize));
  const safeCurrentPage = Math.min(currentPage, totalPages);

  const paginatedDocuments = useMemo(() => {
    const start = (safeCurrentPage - 1) * pageSize;
    return groupedDocuments.slice(start, start + pageSize);
  }, [groupedDocuments, safeCurrentPage, pageSize]);

  const paginatedClauses = useMemo(() => {
    const start = (safeCurrentPage - 1) * pageSize;
    return filteredClauses.slice(start, start + pageSize);
  }, [filteredClauses, safeCurrentPage, pageSize]);

  const handleExportExcel = () => {
    const rows: string[][] = [
      [
        "STT",
        "Số ký hiệu",
        "Tên văn bản",
        "Loại văn bản",
        "Cơ quan ban hành",
        "Ngày ban hành",
        "Ngày hiệu lực",
        "Ngày hết hiệu lực",
        "Tình trạng hiệu lực",
        "Điều khoản tiêu biểu",
      ],
    ];

    groupedDocuments.forEach((doc, idx) => {
      const topClause = doc.matched_clauses[0];
      const clauseSummary = topClause
        ? `Điều ${topClause.article_number} (Khoản ${topClause.clause_number}): ${topClause.article_title}`
        : doc.doc_summary || "";
      rows.push([
        String(idx + 1),
        doc.doc_number,
        doc.doc_title,
        doc.doc_type,
        doc.issuing_body || "",
        formatDateVN(doc.issued_date),
        formatDateVN(doc.effective_date),
        formatDateVN(doc.expiration_date),
        doc.status,
        clauseSummary.replace(/\r?\n/g, " "),
      ]);
    });

    const csvContent =
      "\uFEFF" +
      rows
        .map((r) =>
          r.map((cell) => `"${String(cell).replace(/"/g, '""')}"`).join(",")
        )
        .join("\r\n");

    const blob = new Blob([csvContent], { type: "text/csv;charset=utf-8;" });
    const url = window.URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    const dateTag = new Date().toISOString().slice(0, 10);
    link.setAttribute(
      "download",
      `SmartLegal_BaoCao_TraCuu_${searchedQuery || "DanhMuc"}_${dateTag}.csv`
    );
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.URL.revokeObjectURL(url);
  };

  const handleOpenPdfModal = async (doc: GroupedDocumentResult) => {
    setPdfModalState({
      open: true,
      loading: true,
      doc,
      detail: null,
    });
    try {
      const detail = await fetchDocumentDetail(doc.document_id);
      setPdfModalState({
        open: true,
        loading: false,
        doc,
        detail,
      });
    } catch {
      setPdfModalState((prev) => ({ ...prev, loading: false }));
    }
  };

  const handleDownloadDocumentFile = async (doc: GroupedDocumentResult) => {
    try {
      const detail = await fetchDocumentDetail(doc.document_id);
      const clausesHtml = detail.flat_clauses
        .map(
          (c) =>
            `<p style="margin-top:10pt;margin-bottom:4pt;"><b>Điều ${c.article_number}. ${c.article_title} (Khoản ${c.clause_number})</b></p><p style="margin:0 0 8pt 0;text-align:justify;">${c.content_raw}</p>`
        )
        .join("");

      const wordHtml = `
        <html xmlns:o="urn:schemas-microsoft-com:office:office" xmlns:w="urn:schemas-microsoft-com:office:word" xmlns="http://www.w3.org/TR/REC-html40">
        <head><meta charset="utf-8"><title>${doc.doc_number}</title></head>
        <body style="font-family:'Times New Roman',serif;font-size:13pt;line-height:1.5;">
          <table width="100%" style="margin-bottom:16pt;">
            <tr>
              <td width="45%" align="center" valign="top">
                <b>${(doc.issuing_body || "CƠ QUAN BAN HÀNH").toUpperCase()}</b><br/>
                Số: ${doc.doc_number}
              </td>
              <td width="55%" align="center" valign="top">
                <b>CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM</b><br/>
                <b>Độc lập - Tự do - Hạnh phúc</b>
              </td>
            </tr>
          </table>
          <h2 align="center" style="font-size:15pt;text-transform:uppercase;margin-bottom:6pt;">${doc.doc_type}</h2>
          <h3 align="center" style="font-size:14pt;margin-top:0;margin-bottom:14pt;">${doc.doc_title}</h3>
          <p><i>Ngày ban hành: ${formatDateVN(doc.issued_date)} | Ngày có hiệu lực: ${formatDateVN(doc.effective_date)} | Tình trạng: ${doc.status}</i></p>
          <hr/>
          ${clausesHtml}
        </body>
        </html>
      `;

      const blob = new Blob(["\uFEFF", wordHtml], {
        type: "application/msword;charset=utf-8",
      });
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `SmartLegal_${doc.doc_number.replace(/[\/\\:]/g, "_")}.doc`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      console.error("Không thể tải văn bản:", err);
    }
  };

  const handleResultHtmlClick = async (
    e: React.MouseEvent<HTMLDivElement>,
    fallbackDocNumber: string
  ) => {
    const target = e.target as HTMLElement;
    const refSpan = target.closest(".legal-ref") as HTMLElement | null;
    if (!refSpan) return;

    e.preventDefault();
    e.stopPropagation();

    const docNumber = refSpan.getAttribute("data-doc") || fallbackDocNumber;
    const articleStr = refSpan.getAttribute("data-article") || "0";
    const clauseStr = refSpan.getAttribute("data-clause") || "";
    const articleNumber = parseInt(articleStr, 10);
    const clauseNumber = clauseStr ? parseInt(clauseStr, 10) : null;

    if (!docNumber || Number.isNaN(articleNumber) || articleNumber <= 0) return;

    // Bấm lại vào chính điều khoản đang mở để đóng Popup
    if (floatingRef.visible && activeRefElementRef.current === refSpan) {
      closeFloatingRef();
      return;
    }

    if (activeRefElementRef.current) {
      activeRefElementRef.current.classList.remove("legal-ref-active");
    }
    activeRefElementRef.current = refSpan;
    refSpan.classList.add("legal-ref-active");

    const rect = refSpan.getBoundingClientRect();
    const pos = computeAnchoredPopoverPosition(rect);

    setFloatingRef({
      visible: true,
      loading: true,
      docNumber,
      articleNumber,
      clauseNumber,
      top: pos.top,
      left: pos.left,
      placement: pos.placement,
      arrowOffset: pos.arrowOffset,
      data: null,
      error: null,
    });

    try {
      const lookupData = await lookupReferencedClause({
        doc_number: docNumber,
        article: articleNumber,
        clause: clauseNumber,
      });
      setFloatingRef((prev) => ({ ...prev, loading: false, data: lookupData }));
    } catch (err: unknown) {
      setFloatingRef((prev) => ({
        ...prev,
        loading: false,
        error:
          err instanceof Error
            ? err.message
            : "Không thể tải điều luật dẫn chiếu.",
      }));
    }
  };

  const renderStatusBadge = (
    status: string,
    effectiveDate?: string | null
  ) => {
    const lower = (status || "").toLowerCase();
    if (lower.includes("hết hiệu lực")) {
      return (
        <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-rose-500/15 text-rose-700 dark:text-rose-300 border border-rose-500/35">
          {lower.includes("một phần")
            ? "Hết hiệu lực một phần"
            : "Hết hiệu lực"}
        </span>
      );
    }
    if (isUpcomingDocument(status, effectiveDate)) {
      return (
        <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-amber-500/15 text-amber-700 dark:text-amber-300 border border-amber-500/40">
          Chưa có hiệu lực
        </span>
      );
    }
    return (
      <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border border-emerald-500/35">
        <CheckCircle2 className="w-3 h-3" />
        Còn hiệu lực
      </span>
    );
  };

  const getStatusAccentBorder = (
    status: string,
    effectiveDate?: string | null
  ): string => {
    const lower = (status || "").toLowerCase();
    if (lower.includes("hết hiệu lực")) return "border-l-rose-500";
    if (isUpcomingDocument(status, effectiveDate)) return "border-l-amber-500";
    return "border-l-emerald-600";
  };

  const pageItems = useMemo(() => {
    const items: Array<number | "ellipsis-left" | "ellipsis-right"> = [];
    if (totalPages <= 7) {
      for (let p = 1; p <= totalPages; p++) items.push(p);
      return items;
    }
    if (safeCurrentPage <= 3) {
      items.push(1, 2, 3, 4, "ellipsis-right", totalPages);
    } else if (safeCurrentPage === 4) {
      items.push(1, 2, 3, 4, 5, "ellipsis-right", totalPages);
    } else if (safeCurrentPage >= totalPages - 2) {
      items.push(
        1,
        "ellipsis-left",
        totalPages - 3,
        totalPages - 2,
        totalPages - 1,
        totalPages
      );
    } else if (safeCurrentPage === totalPages - 3) {
      items.push(
        1,
        "ellipsis-left",
        totalPages - 4,
        totalPages - 3,
        totalPages - 2,
        totalPages - 1,
        totalPages
      );
    } else {
      items.push(
        1,
        "ellipsis-left",
        safeCurrentPage - 1,
        safeCurrentPage,
        safeCurrentPage + 1,
        "ellipsis-right",
        totalPages
      );
    }
    return items;
  }, [safeCurrentPage, totalPages]);

  const activeDateFrom =
    activeDateTab === "issued"
      ? issuedDateFrom
      : activeDateTab === "effective"
      ? effectiveDateFrom
      : expiredDateFrom;
  const activeDateTo =
    activeDateTab === "issued"
      ? issuedDateTo
      : activeDateTab === "effective"
      ? effectiveDateTo
      : expiredDateTo;

  const handleActiveDateFromChange = (val: string) => {
    if (activeDateTab === "issued") setIssuedDateFrom(val);
    else if (activeDateTab === "effective") setEffectiveDateFrom(val);
    else setExpiredDateFrom(val);
    setCurrentPage(1);
  };

  const handleActiveDateToChange = (val: string) => {
    if (activeDateTab === "issued") setIssuedDateTo(val);
    else if (activeDateTab === "effective") setEffectiveDateTo(val);
    else setExpiredDateTo(val);
    setCurrentPage(1);
  };

  const topicPredictionData = useMemo(() => {
    const raw = query.trim();
    if (raw.length < 2) return null;

    const detectedRule = detectFrontendLegalTopic(raw);
    const terms = extractHighlightTerms(raw);
    const wordBoundaryRegex =
      terms.length > 0
        ? new RegExp(
            `(?<![\\p{L}\\p{N}])(${terms.map(escapeRegExp).join("|")})(?![\\p{L}\\p{N}])`,
            "iu"
          )
        : null;

    const matchedDocs = visibleDocuments
      .filter((d) => {
        const titleLower = (d.title || "").toLowerCase();
        const numLower = (d.doc_number || "").toLowerCase();
        const summaryLower = (d.summary || "").toLowerCase();
        const sectorLower = (d.field_sector || "").toLowerCase();

        if (numLower.includes(raw.toLowerCase())) return true;

        if (detectedRule) {
          const isTopicSector = sectorLower.includes(
            detectedRule.topicSector.split("-")[0].trim().toLowerCase()
          );
          const hasTopicTitleKw = detectedRule.titleKeywords.some((kw) =>
            titleLower.includes(kw)
          );
          const hasExactTerm = wordBoundaryRegex
            ? wordBoundaryRegex.test(d.title || "") ||
              wordBoundaryRegex.test(d.summary || "")
            : false;

          if (hasExactTerm && (isTopicSector || hasTopicTitleKw)) return true;
          if (isTopicSector && hasTopicTitleKw) return true;
          return false;
        }

        return wordBoundaryRegex
          ? wordBoundaryRegex.test(titleLower) ||
              wordBoundaryRegex.test(summaryLower)
          : false;
      })
      .slice(0, 5);

    const suggestedPhrases = detectedRule
      ? detectedRule.suggestedQueries
      : QUICK_KEYWORD_SUGGESTIONS.filter((k) =>
          k.toLowerCase().includes(raw.toLowerCase())
        ).slice(0, 4);

    if (
      !detectedRule &&
      matchedDocs.length === 0 &&
      suggestedPhrases.length === 0
    ) {
      return null;
    }

    return {
      topicSector: detectedRule?.topicSector || null,
      suggestedPhrases,
      matchedDocs,
    };
  }, [query, visibleDocuments]);

  return (
    <div className="space-y-5">
      {/* 1. KHỐI TÌM KIẾM GỌN GÀNG, ĐỒNG BỘ SÁNG / TỐI (#B6DFED & #002941) */}
      <section className="rounded-3xl border sl-surface overflow-visible">
        <div className="px-4 sm:px-8 py-6 sl-hero rounded-t-3xl border-b space-y-4">
          <div className="text-center space-y-1 max-w-2xl mx-auto">
            <h1 className="text-xl sm:text-2xl font-extrabold tracking-tight sl-text-primary">
              Tra Cứu Văn Bản & Điều Khoản Pháp Luật
            </h1>
            <p className="text-xs sm:text-sm sl-text-secondary font-medium">
              Tìm theo từ khóa, số hiệu văn bản hoặc tình huống pháp lý thực tế
            </p>
          </div>

          <form onSubmit={handleSubmit} className="max-w-5xl mx-auto space-y-3">
            {/* Thanh nhập liệu + Nút Bộ lọc nâng cao */}
            <div className="relative">
              <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-2.5">
                <div className="flex-1 flex items-center sl-surface rounded-2xl p-1.5 border-2 sl-border-strong focus-within:border-[#0ea5e9] dark:focus-within:border-[#bae6fd] transition">
                  <Search className="w-5 h-5 sl-text-secondary ml-3 shrink-0" />
                  <input
                    type="text"
                    value={query}
                    onFocus={() => setShowPredictions(true)}
                    onBlur={() => {
                      window.setTimeout(() => setShowPredictions(false), 180);
                    }}
                    onChange={(e) => {
                      setQuery(e.target.value);
                      setShowPredictions(true);
                    }}
                    placeholder="Nhập từ khóa (VD: sa thải, hiếp dâm, lương hưu), số hiệu hoặc tình huống..."
                    className="w-full bg-transparent px-3 py-2 sl-text-primary placeholder:opacity-60 text-sm sm:text-base font-medium outline-none"
                  />
                  {query && (
                    <button
                      type="button"
                      onClick={() => {
                        setQuery("");
                        setSearchedQuery("");
                        setResults([]);
                      }}
                      className="p-1.5 sl-text-muted hover:opacity-100 rounded-full transition cursor-pointer"
                      title="Xóa từ khóa"
                    >
                      <X className="w-4 h-4" />
                    </button>
                  )}
                  <button
                    type="submit"
                    disabled={loading}
                    onClick={() => setShowPredictions(false)}
                    className="px-5 py-2.5 rounded-xl sl-btn-primary font-bold text-sm flex items-center gap-2 shadow-xs transition cursor-pointer shrink-0"
                  >
                    {loading ? (
                      <>
                        <Loader2 className="w-4 h-4 animate-spin" />
                        <span>Đang tìm...</span>
                      </>
                    ) : (
                      <>
                        <Search className="w-4 h-4" />
                        <span>Tìm kiếm</span>
                      </>
                    )}
                  </button>
                </div>

                <button
                  type="button"
                  onClick={() => setShowAdvancedSearch((prev) => !prev)}
                  className={`inline-flex items-center justify-center gap-2 px-4 py-3 rounded-2xl text-xs sm:text-sm font-bold border-2 transition cursor-pointer shrink-0 ${
                    showAdvancedSearch || activeFiltersCount > 0
                      ? "sl-btn-primary shadow-xs"
                      : "sl-surface sl-text-primary sl-border-strong hover:border-[#0ea5e9]"
                  }`}
                >
                  <SlidersHorizontal className="w-4 h-4" />
                  <span>Bộ lọc nâng cao</span>
                  {activeFiltersCount > 0 && (
                    <span className="px-1.5 py-0.5 rounded-full bg-[#bae6fd] text-[#082f49] text-[11px] font-extrabold leading-none">
                      {activeFiltersCount}
                    </span>
                  )}
                  <ChevronDown
                    className={`w-4 h-4 transition ${
                      showAdvancedSearch ? "rotate-180" : ""
                    }`}
                  />
                </button>
              </div>

              {/* Hộp dự đoán chủ đề */}
              {showPredictions && topicPredictionData && (
                <div className="absolute left-0 right-0 top-full mt-2 z-50 sl-surface rounded-2xl border-2 sl-border-strong shadow-2xl p-4 text-left space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-2 border-b sl-border pb-2">
                    <div className="flex items-center gap-2">
                      <span className="text-xs font-extrabold uppercase tracking-wider sl-text-secondary">
                        Gợi ý theo đề tài
                      </span>
                      {topicPredictionData.topicSector && (
                        <span className="px-2.5 py-0.5 rounded-lg bg-[#075985] text-[#bae6fd] text-xs font-bold">
                          {topicPredictionData.topicSector}
                        </span>
                      )}
                    </div>
                    {topicPredictionData.topicSector && (
                      <button
                        type="button"
                        onMouseDown={(e) => {
                          e.preventDefault();
                          setSelectedFieldSector(
                            topicPredictionData.topicSector || ""
                          );
                          setShowPredictions(false);
                        }}
                        className="text-xs font-bold sl-text-secondary hover:underline cursor-pointer"
                      >
                        Chỉ tìm trong lĩnh vực này →
                      </button>
                    )}
                  </div>

                  {topicPredictionData.suggestedPhrases.length > 0 && (
                    <div className="flex flex-wrap gap-1.5">
                      {topicPredictionData.suggestedPhrases.map((phrase) => (
                        <button
                          key={phrase}
                          type="button"
                          onMouseDown={(e) => {
                            e.preventDefault();
                            setQuery(phrase);
                            setShowPredictions(false);
                            void executeSearch(phrase);
                          }}
                          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl sl-badge-ice hover:bg-[#075985] hover:text-[#bae6fd] text-xs font-bold transition cursor-pointer"
                        >
                          <Search className="w-3 h-3" />
                          <span>{phrase}</span>
                        </button>
                      ))}
                    </div>
                  )}

                  {topicPredictionData.matchedDocs.length > 0 && (
                    <div className="divide-y sl-border rounded-xl border sl-border overflow-hidden">
                      {topicPredictionData.matchedDocs.map((d) => (
                        <button
                          key={d.id}
                          type="button"
                          onMouseDown={(e) => {
                            e.preventDefault();
                            setShowPredictions(false);
                            onOpenInReader(d.id, 1, 1);
                          }}
                          className="w-full px-3.5 py-2 sl-elevated hover:bg-[#bae6fd]/45 flex items-center justify-between gap-3 text-left transition cursor-pointer"
                        >
                          <div className="min-w-0 flex-1 flex items-center gap-2">
                            <span className="px-2 py-0.5 rounded bg-[#075985] text-[#bae6fd] text-[11px] font-bold shrink-0">
                              {d.doc_number}
                            </span>
                            <span className="text-xs font-bold sl-text-primary truncate">
                              {d.title}
                            </span>
                          </div>
                          <span className="px-2 py-0.5 rounded-md sl-badge-ice text-[10px] font-bold shrink-0">
                            {d.field_sector || d.doc_type}
                          </span>
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </div>

            {/* Thanh Phạm vi & Chế độ tìm kiếm gọn gàng */}
            <div className="flex flex-wrap items-center justify-center gap-2 text-xs">
              <div className="inline-flex flex-wrap items-center gap-1 sl-surface p-1 rounded-xl border">
                <span className="sl-text-muted font-bold px-2">Phạm vi:</span>
                {(
                  [
                    { id: "all", label: "Tất cả" },
                    { id: "content", label: "Nội dung" },
                    { id: "title", label: "Tiêu đề" },
                    { id: "doc_number", label: "Số hiệu" },
                  ] as const
                ).map((opt) => (
                  <button
                    key={opt.id}
                    type="button"
                    onClick={() => setSearchIn(opt.id)}
                    className={`px-2.5 py-1 rounded-lg font-bold transition cursor-pointer ${
                      searchIn === opt.id
                        ? "sl-btn-primary"
                        : "sl-text-secondary hover:bg-[#bae6fd]/45"
                    }`}
                  >
                    {opt.label}
                  </button>
                ))}
              </div>

              <div className="inline-flex items-center gap-1.5 sl-surface px-3 py-1 rounded-xl border">
                <span className="sl-text-muted font-bold">Chế độ:</span>
                <select
                  value={matchMode}
                  onChange={(e) =>
                    setMatchMode(
                      e.target.value as
                        | "contains_words"
                        | "exact_phrase"
                        | "ai_hybrid"
                    )
                  }
                  className="bg-transparent sl-text-primary font-bold text-xs outline-none cursor-pointer py-0.5"
                >
                  <option
                    value="contains_words"
                    className="bg-white text-[#082f49] dark:bg-[#082f49] dark:text-white"
                  >
                    Có chứa từ khóa
                  </option>
                  <option
                    value="exact_phrase"
                    className="bg-white text-[#082f49] dark:bg-[#082f49] dark:text-white"
                  >
                    Chính xác cụm từ
                  </option>
                  <option
                    value="ai_hybrid"
                    className="bg-white text-[#082f49] dark:bg-[#082f49] dark:text-white"
                  >
                    Phân tích tình huống AI
                  </option>
                </select>
              </div>
            </div>

            {/* BẢNG BỘ LỌC NÂNG CAO DUY NHẤT, GỌN & ĐỒNG BỘ HOÀN TOÀN VỚI BACKEND */}
            {showAdvancedSearch && (
              <div className="rounded-2xl overflow-hidden border-2 sl-matrix text-left shadow-lg">
                {/* Hàng 1: 4 cột lọc phân loại */}
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3.5 p-4 border-b sl-border">
                  <div className="space-y-1.5">
                    <label className="text-[11px] font-extrabold uppercase tracking-wider sl-text-secondary block">
                      1. Loại văn bản
                    </label>
                    <select
                      value={selectedDocTypes.length === 1 ? selectedDocTypes[0] : ""}
                      onChange={(e) => {
                        const val = e.target.value;
                        setSelectedDocTypes(val ? [val] : []);
                        setCurrentPage(1);
                      }}
                      className="w-full sl-input border rounded-xl px-3 py-2 text-xs font-bold outline-none cursor-pointer"
                    >
                      <option value="">
                        {selectedDocTypes.length > 1
                          ? `Đang chọn ${selectedDocTypes.length} loại`
                          : "Tất cả loại văn bản"}
                      </option>
                      {allDocTypes.map((dt) => (
                        <option key={dt} value={dt}>
                          {dt}
                        </option>
                      ))}
                    </select>
                    <div className="flex flex-wrap gap-1 pt-0.5">
                      {["Luật", "Bộ luật", "Nghị định", "Thông tư", "Quyết định"].map(
                        (quickType) => {
                          const active = selectedDocTypes.includes(quickType);
                          return (
                            <button
                              key={quickType}
                              type="button"
                              onClick={() => {
                                toggleCheckbox(
                                  quickType,
                                  selectedDocTypes,
                                  setSelectedDocTypes
                                );
                              }}
                              className={`px-2 py-0.5 rounded-md text-[11px] font-bold border transition cursor-pointer ${
                                active
                                  ? "bg-[#075985] text-[#bae6fd] border-[#075985]"
                                  : "sl-elevated sl-text-secondary sl-border hover:border-[#0ea5e9]"
                              }`}
                            >
                              {quickType}
                            </button>
                          );
                        }
                      )}
                    </div>
                  </div>

                  <div className="space-y-1.5">
                    <div className="flex items-center justify-between">
                      <label className="text-[11px] font-extrabold uppercase tracking-wider sl-text-secondary">
                        2. Cơ quan ban hành
                      </label>
                      <span className="text-[10px] font-bold px-1.5 py-0.5 rounded bg-[#075985] text-[#bae6fd]">
                        {lockedIssuingBody
                          ? "Cố định"
                          : availableIssuingBodies.length}
                      </span>
                    </div>
                    <select
                      value={
                        lockedIssuingBody
                          ? lockedIssuingBody
                          : selectedIssuingBodies.length === 1
                          ? selectedIssuingBodies[0]
                          : ""
                      }
                      disabled={Boolean(lockedIssuingBody)}
                      onChange={(e) => {
                        const val = e.target.value;
                        setSelectedIssuingBodies(val ? [val] : []);
                        setCurrentPage(1);
                      }}
                      className={`w-full sl-input border rounded-xl px-3 py-2 text-xs font-bold outline-none ${
                        lockedIssuingBody
                          ? "opacity-80 cursor-not-allowed"
                          : "cursor-pointer"
                      }`}
                    >
                      {!lockedIssuingBody && (
                        <option value="">
                          {selectedIssuingBodies.length > 1
                            ? `Đang chọn ${selectedIssuingBodies.length} cơ quan`
                            : "Tất cả cơ quan"}
                        </option>
                      )}
                      {groupedAvailableBodies.central.length > 0 && (
                        <optgroup label="Cơ quan Trung ương">
                          {groupedAvailableBodies.central.map((body) => (
                            <option key={body} value={body}>
                              {body}
                            </option>
                          ))}
                        </optgroup>
                      )}
                      {groupedAvailableBodies.local.length > 0 && (
                        <optgroup label="Cơ quan Địa phương (HĐND / UBND / Sở ngành)">
                          {groupedAvailableBodies.local.map((body) => (
                            <option key={body} value={body}>
                              {body}
                            </option>
                          ))}
                        </optgroup>
                      )}
                    </select>
                    <p className="text-[11px] sl-text-muted leading-tight">
                      {lockedIssuingBody
                        ? `Tự động khóa thẩm quyền duy nhất: ${lockedIssuingBody}`
                        : selectedDocTypes.length > 0
                        ? `Đang lọc thẩm quyền ban hành ${selectedDocTypes.join(", ")}`
                        : "Tự động thu gọn khi chọn Loại văn bản"}
                    </p>
                  </div>

                  <div className="space-y-1.5">
                    <label className="text-[11px] font-extrabold uppercase tracking-wider sl-text-secondary block">
                      3. Lĩnh vực pháp luật
                    </label>
                    <select
                      value={selectedFieldSector}
                      onChange={(e) => {
                        setSelectedFieldSector(e.target.value);
                        setCurrentPage(1);
                      }}
                      className="w-full sl-input border rounded-xl px-3 py-2 text-xs font-bold outline-none cursor-pointer"
                    >
                      <option value="">Tất cả lĩnh vực</option>
                      {allFieldSectors.map((sec) => (
                        <option key={sec} value={sec}>
                          {sec}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div className="space-y-1.5">
                    <label className="text-[11px] font-extrabold uppercase tracking-wider sl-text-secondary block">
                      4. Cấp & Địa phương
                    </label>
                    <div className="grid grid-cols-2 gap-2">
                      <select
                        value={dbLevel}
                        onChange={(e) => {
                          const val = e.target.value as
                            | "all"
                            | "central"
                            | "local";
                          setDbLevel(val);
                          if (val === "central") setSelectedProvince("");
                          setCurrentPage(1);
                        }}
                        className="w-full sl-input border rounded-xl px-2.5 py-2 text-xs font-bold outline-none cursor-pointer"
                      >
                        <option value="all">Toàn quốc</option>
                        <option value="central">Trung ương</option>
                        <option value="local">Địa phương</option>
                      </select>
                      <select
                        value={selectedProvince}
                        onChange={(e) => {
                          const prov = e.target.value;
                          setSelectedProvince(prov);
                          if (prov) setDbLevel("local");
                          setCurrentPage(1);
                        }}
                        className="w-full sl-input border rounded-xl px-2.5 py-2 text-xs font-bold outline-none cursor-pointer"
                      >
                        <option value="">Tỉnh / TP</option>
                        {VIETNAM_PROVINCES.map((prov) => (
                          <option key={prov} value={prov}>
                            {prov}
                          </option>
                        ))}
                      </select>
                    </div>
                  </div>
                </div>

                {/* Hàng 2: Mốc thời gian */}
                <div className="p-4 border-b sl-border space-y-2.5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="inline-flex flex-wrap items-center gap-1 sl-elevated p-1 rounded-xl border sl-border">
                      {(
                        [
                          {
                            id: "issued",
                            label: "Ngày ban hành",
                            hasVal: Boolean(issuedDateFrom || issuedDateTo),
                          },
                          {
                            id: "effective",
                            label: "Ngày hiệu lực",
                            hasVal: Boolean(
                              effectiveDateFrom || effectiveDateTo
                            ),
                          },
                          {
                            id: "expired",
                            label: "Ngày hết hiệu lực",
                            hasVal: Boolean(expiredDateFrom || expiredDateTo),
                          },
                        ] as const
                      ).map((tab) => (
                        <button
                          key={tab.id}
                          type="button"
                          onClick={() => setActiveDateTab(tab.id)}
                          className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-lg text-xs font-bold transition cursor-pointer ${
                            activeDateTab === tab.id
                              ? "bg-[#075985] text-[#bae6fd]"
                              : "sl-text-secondary hover:bg-[#bae6fd]/45"
                          }`}
                        >
                          <Calendar className="w-3.5 h-3.5" />
                          <span>{tab.label}</span>
                          {tab.hasVal && (
                            <span className="w-2 h-2 rounded-full bg-amber-500" />
                          )}
                        </button>
                      ))}
                    </div>

                    <div className="flex items-center gap-1.5">
                      <span className="text-[11px] font-bold sl-text-muted">
                        Chọn nhanh năm:
                      </span>
                      {["2026", "2025", "2024", "2023"].map((yr) => {
                        const isYr =
                          activeDateFrom === `${yr}-01-01` &&
                          activeDateTo === `${yr}-12-31`;
                        return (
                          <button
                            key={yr}
                            type="button"
                            onClick={() => {
                              if (isYr) {
                                handleActiveDateFromChange("");
                                handleActiveDateToChange("");
                              } else {
                                handleActiveDateFromChange(`${yr}-01-01`);
                                handleActiveDateToChange(`${yr}-12-31`);
                              }
                            }}
                            className={`px-2.5 py-1 rounded-lg text-xs font-bold border transition cursor-pointer ${
                              isYr
                                ? "bg-[#075985] text-[#bae6fd] border-[#075985]"
                                : "sl-surface sl-text-secondary sl-border hover:border-[#0ea5e9]"
                            }`}
                          >
                            {yr}
                          </button>
                        );
                      })}
                    </div>
                  </div>

                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    <div className="flex items-center gap-2 sl-input border rounded-xl px-3.5 py-2">
                      <span className="text-xs font-bold sl-text-secondary shrink-0">
                        Từ ngày:
                      </span>
                      <input
                        type="date"
                        value={activeDateFrom}
                        onChange={(e) =>
                          handleActiveDateFromChange(e.target.value)
                        }
                        className="w-full bg-transparent text-xs font-bold sl-text-primary outline-none"
                      />
                    </div>
                    <div className="flex items-center gap-2 sl-input border rounded-xl px-3.5 py-2">
                      <span className="text-xs font-bold sl-text-secondary shrink-0">
                        Đến ngày:
                      </span>
                      <input
                        type="date"
                        value={activeDateTo}
                        onChange={(e) =>
                          handleActiveDateToChange(e.target.value)
                        }
                        className="w-full bg-transparent text-xs font-bold sl-text-primary outline-none"
                      />
                    </div>
                  </div>
                </div>

                {/* Hàng 3: Tóm tắt bộ lọc đang bật & Nút Đặt lại / Áp dụng */}
                <div className="px-4 py-3 sl-matrix-footer flex flex-wrap items-center justify-between gap-3">
                  <div className="flex flex-wrap items-center gap-1.5 text-xs">
                    {activeFiltersCount === 0 ? (
                      <span className="sl-text-muted font-medium">
                        Chưa chọn điều kiện lọc nâng cao nào.
                      </span>
                    ) : (
                      <>
                        <span className="sl-text-secondary font-bold mr-1">
                          Đang lọc:
                        </span>
                        {selectedDocTypes.map((dt) => (
                          <FilterChip
                            key={dt}
                            label={dt}
                            onRemove={() =>
                              setSelectedDocTypes((prev) =>
                                prev.filter((x) => x !== dt)
                              )
                            }
                          />
                        ))}
                        {selectedIssuingBodies
                          .filter((ib) => ib !== lockedIssuingBody)
                          .map((ib) => (
                            <FilterChip
                              key={ib}
                              label={ib}
                              onRemove={() =>
                                setSelectedIssuingBodies((prev) =>
                                  prev.filter((x) => x !== ib)
                                )
                              }
                            />
                          ))}
                        {selectedFieldSector && (
                          <FilterChip
                            label={selectedFieldSector}
                            onRemove={() => setSelectedFieldSector("")}
                          />
                        )}
                        {dbLevel !== "all" && (
                          <FilterChip
                            label={
                              dbLevel === "central"
                                ? "Cấp Trung ương"
                                : "Cấp Địa phương"
                            }
                            onRemove={() => {
                              setDbLevel("all");
                              setSelectedProvince("");
                            }}
                          />
                        )}
                        {selectedProvince && (
                          <FilterChip
                            label={`Tỉnh/TP: ${selectedProvince}`}
                            onRemove={() => setSelectedProvince("")}
                          />
                        )}
                        {selectedStatuses.map((st) => (
                          <FilterChip
                            key={st}
                            label={st}
                            onRemove={() =>
                              setSelectedStatuses((prev) =>
                                prev.filter((x) => x !== st)
                              )
                            }
                          />
                        ))}
                        {(issuedDateFrom || issuedDateTo) && (
                          <FilterChip
                            label={`Ban hành: ${formatDateVN(issuedDateFrom)} → ${formatDateVN(issuedDateTo)}`}
                            onRemove={() => {
                              setIssuedDateFrom("");
                              setIssuedDateTo("");
                            }}
                          />
                        )}
                        {(effectiveDateFrom || effectiveDateTo) && (
                          <FilterChip
                            label={`Hiệu lực: ${formatDateVN(effectiveDateFrom)} → ${formatDateVN(effectiveDateTo)}`}
                            onRemove={() => {
                              setEffectiveDateFrom("");
                              setEffectiveDateTo("");
                            }}
                          />
                        )}
                        {(expiredDateFrom || expiredDateTo) && (
                          <FilterChip
                            label={`Hết hiệu lực: ${formatDateVN(expiredDateFrom)} → ${formatDateVN(expiredDateTo)}`}
                            onRemove={() => {
                              setExpiredDateFrom("");
                              setExpiredDateTo("");
                            }}
                          />
                        )}
                      </>
                    )}
                  </div>

                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={handleClearFilters}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl sl-surface border sl-border-strong sl-text-primary hover:border-[#0ea5e9] text-xs font-bold transition cursor-pointer"
                    >
                      <RotateCcw className="w-3.5 h-3.5" />
                      <span>Đặt lại lọc</span>
                    </button>

                    <button
                      type="submit"
                      disabled={loading}
                      className="inline-flex items-center gap-1.5 px-4 py-1.5 rounded-xl sl-btn-primary text-xs font-extrabold shadow-xs transition cursor-pointer"
                    >
                      <Search className="w-3.5 h-3.5" />
                      <span>Áp dụng</span>
                    </button>
                  </div>
                </div>
              </div>
            )}
          </form>

          {/* Gợi ý tra cứu nhanh */}
          <div className="flex flex-wrap items-center justify-center gap-1.5 pt-0.5 max-w-4xl mx-auto">
            <span className="text-[11px] font-bold uppercase tracking-wider sl-text-muted mr-1">
              Gợi ý:
            </span>
            {QUICK_KEYWORD_SUGGESTIONS.map((kw) => (
              <button
                key={kw}
                type="button"
                onClick={() => {
                  setQuery(kw);
                  setShowPredictions(false);
                  void executeSearch(kw);
                }}
                className="px-2.5 py-1 rounded-xl text-xs font-bold sl-surface hover:bg-[#075985] sl-text-primary hover:text-[#bae6fd] border transition cursor-pointer"
              >
                {kw}
              </button>
            ))}
          </div>
        </div>
      </section>

      {/* 2. BỐ CỤC 2 CỘT: CỘT LỌC NHANH BÊN TRÁI (3/12) & DANH SÁCH KẾT QUẢ (9/12) */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        {/* CỘT TRÁI: DANH MỤC LỌC NHANH */}
        <aside className="lg:col-span-3 space-y-4">
          <div className="sl-surface rounded-2xl border p-4 space-y-4">
            <div className="flex items-center justify-between border-b sl-border pb-3">
              <div className="flex items-center gap-2">
                <SlidersHorizontal className="w-4 h-4 sl-text-secondary" />
                <span className="text-sm font-bold sl-text-primary">
                  Danh mục lọc nhanh
                </span>
                {(selectedDocTypes.length > 0 ||
                  selectedIssuingBodies.length > 0 ||
                  selectedStatuses.length > 0) && (
                  <span className="px-2 py-0.5 rounded-full text-[11px] font-bold bg-[#075985] text-[#bae6fd]">
                    {selectedDocTypes.length +
                      selectedIssuingBodies.length +
                      selectedStatuses.length}
                  </span>
                )}
              </div>
              <button
                type="button"
                onClick={handleClearFilters}
                className="inline-flex items-center gap-1 text-xs sl-text-muted hover:underline transition cursor-pointer"
              >
                <RotateCcw className="w-3 h-3" />
                <span>Đặt lại</span>
              </button>
            </div>

            {/* Nhóm 1: Loại hình văn bản */}
            <div className="space-y-2 border-b sl-border pb-3.5">
              <button
                type="button"
                onClick={() =>
                  setOpenFilterSections((p) => ({ ...p, type: !p.type }))
                }
                className="w-full flex items-center justify-between text-xs font-bold uppercase tracking-wider sl-text-secondary cursor-pointer"
              >
                <span>Loại hình văn bản</span>
                <ChevronDown
                  className={`w-4 h-4 transition ${
                    openFilterSections.type ? "rotate-180" : ""
                  }`}
                />
              </button>
              {openFilterSections.type && (
                <div className="space-y-2 pt-1">
                  <div className="relative">
                    <input
                      type="text"
                      value={typeFilterSearch}
                      onChange={(e) => setTypeFilterSearch(e.target.value)}
                      placeholder="Tìm loại văn bản..."
                      className="w-full sl-input border rounded-xl pl-3 pr-8 py-1.5 text-xs outline-none"
                    />
                    <Search className="w-3.5 h-3.5 sl-text-muted absolute right-2.5 top-1/2 -translate-y-1/2" />
                  </div>
                  <div className="space-y-1.5 max-h-44 overflow-y-auto pr-1">
                    {allDocTypes
                      .filter((t) =>
                        t.toLowerCase().includes(typeFilterSearch.toLowerCase())
                      )
                      .map((dt) => (
                        <label
                          key={dt}
                          className="flex items-center gap-2.5 text-xs sl-text-primary cursor-pointer py-0.5"
                        >
                          <input
                            type="checkbox"
                            checked={selectedDocTypes.includes(dt)}
                            onChange={() =>
                              toggleCheckbox(
                                dt,
                                selectedDocTypes,
                                setSelectedDocTypes
                              )
                            }
                            className="w-3.5 h-3.5 rounded accent-[#0ea5e9]"
                          />
                          <span>{dt}</span>
                        </label>
                      ))}
                  </div>
                </div>
              )}
            </div>

            {/* Nhóm 2: Cơ quan ban hành */}
            <div className="space-y-2 border-b sl-border pb-3.5">
              <button
                type="button"
                onClick={() =>
                  setOpenFilterSections((p) => ({ ...p, body: !p.body }))
                }
                className="w-full flex items-center justify-between text-xs font-bold uppercase tracking-wider sl-text-secondary cursor-pointer"
              >
                <span>
                  Cơ quan ban hành{" "}
                  {selectedDocTypes.length > 0 && (
                    <span className="text-[10px] font-bold normal-case">
                      ({availableIssuingBodies.length})
                    </span>
                  )}
                </span>
                <ChevronDown
                  className={`w-4 h-4 transition ${
                    openFilterSections.body ? "rotate-180" : ""
                  }`}
                />
              </button>
              {openFilterSections.body && (
                <div className="space-y-2 pt-1">
                  {selectedDocTypes.length > 0 && (
                    <div className="text-[11px] sl-badge-ice rounded-lg px-2.5 py-1">
                      Lọc theo: <b>{selectedDocTypes.join(", ")}</b>
                    </div>
                  )}
                  <div className="relative">
                    <input
                      type="text"
                      value={bodyFilterSearch}
                      onChange={(e) => setBodyFilterSearch(e.target.value)}
                      placeholder="Tìm cơ quan..."
                      className="w-full sl-input border rounded-xl pl-3 pr-8 py-1.5 text-xs outline-none"
                    />
                    <Search className="w-3.5 h-3.5 sl-text-muted absolute right-2.5 top-1/2 -translate-y-1/2" />
                  </div>
                  <div className="space-y-1.5 max-h-48 overflow-y-auto pr-1">
                    {availableIssuingBodies
                      .filter((b) =>
                        b.toLowerCase().includes(bodyFilterSearch.toLowerCase())
                      )
                      .map((body) => {
                        const isLocked = lockedIssuingBody === body;
                        return (
                          <label
                            key={body}
                            className={`flex items-center gap-2.5 text-xs sl-text-primary py-0.5 ${
                              isLocked ? "cursor-not-allowed opacity-90" : "cursor-pointer"
                            }`}
                          >
                            <input
                              type="checkbox"
                              checked={selectedIssuingBodies.includes(body)}
                              disabled={Boolean(lockedIssuingBody)}
                              onChange={() => {
                                if (lockedIssuingBody) return;
                                toggleCheckbox(
                                  body,
                                  selectedIssuingBodies,
                                  setSelectedIssuingBodies
                                );
                              }}
                              className="w-3.5 h-3.5 rounded accent-[#0ea5e9]"
                            />
                            <span className="truncate" title={body}>
                              {body}
                              {isLocked ? " (Cố định)" : ""}
                            </span>
                          </label>
                        );
                      })}
                  </div>
                </div>
              )}
            </div>

            {/* Nhóm 3: Hiệu lực pháp lý */}
            <div className="space-y-2">
              <button
                type="button"
                onClick={() =>
                  setOpenFilterSections((p) => ({ ...p, status: !p.status }))
                }
                className="w-full flex items-center justify-between text-xs font-bold uppercase tracking-wider sl-text-secondary cursor-pointer"
              >
                <span>Hiệu lực pháp lý</span>
                <ChevronDown
                  className={`w-4 h-4 transition ${
                    openFilterSections.status ? "rotate-180" : ""
                  }`}
                />
              </button>
              {openFilterSections.status && (
                <div className="space-y-1.5 pt-1">
                  {[
                    "Còn hiệu lực",
                    "Chưa có hiệu lực",
                    "Hết hiệu lực một phần",
                    "Hết hiệu lực",
                  ].map((st) => (
                    <label
                      key={st}
                      className="flex items-center gap-2.5 text-xs sl-text-primary cursor-pointer py-0.5"
                    >
                      <input
                        type="checkbox"
                        checked={selectedStatuses.includes(st)}
                        onChange={() =>
                          toggleCheckbox(
                            st,
                            selectedStatuses,
                            setSelectedStatuses
                          )
                        }
                        className="w-3.5 h-3.5 rounded accent-[#0ea5e9]"
                      />
                      <span>{st}</span>
                    </label>
                  ))}
                </div>
              )}
            </div>
          </div>
        </aside>

        {/* CỘT PHẢI: THANH CÔNG CỤ & DANH SÁCH KẾT QUẢ (9/12) */}
        <div className="lg:col-span-9 space-y-4">
          {/* Thanh công cụ kết quả */}
          <div className="sl-surface rounded-2xl border p-3.5 flex flex-col xl:flex-row xl:items-center justify-between gap-3">
            {/* Nhóm lọc nhanh trạng thái hiệu lực */}
            <div className="flex flex-wrap items-center gap-1.5">
              {[
                {
                  value: "",
                  label: `Tất cả (${visibleDocuments.length})`,
                },
                { value: "Còn hiệu lực", label: "Còn hiệu lực" },
                {
                  value: "Chưa có hiệu lực",
                  label: `Sắp hiệu lực (${upcomingDocumentsCount})`,
                },
                { value: "Hết hiệu lực", label: "Hết hiệu lực" },
              ].map((st) => {
                const active =
                  st.value === ""
                    ? selectedStatuses.length === 0
                    : selectedStatuses.includes(st.value);
                return (
                  <button
                    key={st.label}
                    type="button"
                    onClick={() => {
                      setSelectedStatuses(st.value ? [st.value] : []);
                      if (st.value === "Chưa có hiệu lực") {
                        setSortBy("effective_desc");
                      }
                      setCurrentPage(1);
                    }}
                    className={`px-3 py-1.5 rounded-xl text-xs font-bold transition cursor-pointer ${
                      active
                        ? "bg-[#075985] text-[#bae6fd] shadow-xs"
                        : "sl-elevated sl-text-secondary hover:bg-[#bae6fd]/45"
                    }`}
                  >
                    {st.label}
                  </button>
                );
              })}
            </div>

        {/* Bộ đếm + Chế độ xem + Sắp xếp + Xuất Excel */}
        <div className="flex flex-wrap items-center gap-2.5 text-xs">
          <div className="flex items-center gap-1.5 sl-text-primary mr-1">
            <Layers className="w-4 h-4 sl-text-secondary" />
            <span>
              <strong>{groupedDocuments.length}</strong> văn bản
              {searchedQuery && filteredClauses.length > 0 && (
                <span className="sl-text-muted ml-1">
                  • <strong>{filteredClauses.length}</strong> điều khoản
                </span>
              )}
            </span>
          </div>

          {searchedQuery && (
            <div className="inline-flex rounded-xl sl-muted-box p-0.5 border">
              <button
                type="button"
                onClick={() => {
                  setViewMode("documents");
                  setCurrentPage(1);
                }}
                className={`px-2.5 py-1 rounded-lg font-bold transition cursor-pointer ${
                  viewMode === "documents"
                    ? "bg-[#075985] text-[#bae6fd]"
                    : "sl-text-muted"
                }`}
              >
                Theo văn bản
              </button>
              <button
                type="button"
                onClick={() => {
                  setViewMode("clauses");
                  setCurrentPage(1);
                }}
                className={`px-2.5 py-1 rounded-lg font-bold transition cursor-pointer ${
                  viewMode === "clauses"
                    ? "bg-[#075985] text-[#bae6fd]"
                    : "sl-text-muted"
                }`}
              >
                Theo điều khoản
              </button>
            </div>
          )}

          <select
            value={sortBy}
            onChange={(e) =>
              setSortBy(
                e.target.value as
                  | "relevance"
                  | "issued_desc"
                  | "issued_asc"
                  | "effective_desc"
              )
            }
            className="sl-input border rounded-xl px-2.5 py-1.5 text-xs font-semibold outline-none cursor-pointer"
          >
            <option value="relevance">Độ phù hợp</option>
            <option value="issued_desc">Ban hành mới nhất</option>
            <option value="issued_asc">Ban hành cũ nhất</option>
            <option value="effective_desc">Hiệu lực mới nhất</option>
          </select>

          <button
            type="button"
            onClick={handleExportExcel}
            disabled={groupedDocuments.length === 0}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl sl-badge-ice disabled:opacity-40 text-xs font-bold transition cursor-pointer"
          >
            <FileSpreadsheet className="w-3.5 h-3.5" />
            <span>Xuất Excel</span>
          </button>
        </div>
      </div>

      {/* 3. DANH SÁCH KẾT QUẢ RỘNG RÃI */}
      {error && (
        <div className="bg-rose-500/10 border border-rose-500/40 rounded-2xl p-4 flex items-start gap-3 text-rose-700 dark:text-rose-300">
          <AlertCircle className="w-5 h-5 shrink-0 mt-0.5" />
          <div className="text-sm">{error}</div>
        </div>
      )}

      {loading || (initialLoading && documents.length === 0) ? (
        <div className="py-16 flex flex-col items-center justify-center gap-3 sl-text-muted">
          <Loader2 className="w-8 h-8 animate-spin sl-text-secondary" />
          <span className="text-sm font-medium">
            {loading
              ? "Đang tra cứu văn bản và điều khoản pháp luật..."
              : "Đang tải danh mục văn bản pháp luật..."}
          </span>
        </div>
      ) : totalItemsCount === 0 ? (
        <div className="sl-surface rounded-2xl border p-12 text-center space-y-3">
          <div className="text-base font-bold sl-text-primary">
            Không tìm thấy văn bản pháp luật nào khớp với điều kiện lọc hiện tại.
          </div>
          <p className="text-xs sl-text-muted">
            Thử nới lỏng bộ lọc hoặc nhấn nút bên dưới để xem toàn bộ văn bản.
          </p>
          <button
            type="button"
            onClick={handleResetAll}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl sl-btn-primary text-xs font-bold cursor-pointer"
          >
            <RotateCcw className="w-3.5 h-3.5" />
            <span>Xóa bộ lọc</span>
          </button>
        </div>
      ) : viewMode === "documents" ? (
        <div className="space-y-3.5">
          {paginatedDocuments.map((doc) => {
            const headingText = formatFullDocumentHeading(
              doc.doc_type,
              doc.doc_title,
              doc.doc_number
            );
            const isExpanded = Boolean(expandedDocIds[doc.document_id]);
            const clausesToShow = isExpanded
              ? doc.matched_clauses
              : doc.matched_clauses.slice(0, 2);
            const isUpcoming = isUpcomingDocument(
              doc.status,
              doc.effective_date
            );

            return (
              <div
                key={doc.document_id}
                className={`sl-surface rounded-2xl border hover:border-[#0ea5e9] dark:hover:border-[#bae6fd] border-l-4 ${getStatusAccentBorder(
                  doc.status,
                  doc.effective_date
                )} transition p-5`}
              >
                <div className="flex flex-col md:flex-row justify-between gap-5">
                  <div className="flex-1 space-y-3">
                    <div className="flex flex-wrap items-center gap-2">
                      {isUpcoming && (
                        <span className="px-2 py-0.5 rounded-md bg-rose-600 text-white font-bold text-xs shadow-xs">
                          Mới
                        </span>
                      )}
                      <span className="px-2.5 py-0.5 rounded-lg bg-[#075985] text-[#bae6fd] font-bold text-xs">
                        {doc.doc_number}
                      </span>
                      <span className="px-2.5 py-0.5 rounded-lg sl-badge-ice font-bold text-xs">
                        {doc.doc_type}
                      </span>
                      {doc.field_sector && (
                        <span className="px-2.5 py-0.5 rounded-lg sl-muted-box border text-xs sl-text-secondary font-medium">
                          {doc.field_sector}
                        </span>
                      )}
                      {doc.issuing_body && (
                        <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-lg sl-muted-box border text-xs sl-text-secondary font-medium">
                          <Landmark className="w-3 h-3" />
                          {doc.issuing_body}
                        </span>
                      )}
                    </div>

                    <h3
                      onClick={() =>
                        onOpenInReader(
                          doc.document_id,
                          doc.matched_clauses[0]?.article_number || 1,
                          doc.matched_clauses[0]?.clause_number || 1
                        )
                      }
                      className="text-base sm:text-lg font-bold sl-text-primary hover:underline leading-snug cursor-pointer transition"
                    >
                      {highlightKeywordsInPlainText(headingText, searchedQuery)}
                    </h3>

                    {clausesToShow.length > 0 && (
                      <div className="space-y-2.5 pt-1">
                        {clausesToShow.map((cl) => (
                          <div
                            key={cl.clause_id}
                            className="p-3.5 rounded-xl sl-elevated border space-y-1.5"
                          >
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <button
                                type="button"
                                onClick={() =>
                                  onOpenInReader(
                                    doc.document_id,
                                    cl.article_number,
                                    cl.clause_number
                                  )
                                }
                                className="text-xs sm:text-sm font-bold sl-text-primary hover:underline text-left cursor-pointer"
                              >
                                Điều {cl.article_number}.{" "}
                                {highlightKeywordsInPlainText(
                                  cl.article_title,
                                  searchedQuery
                                )}{" "}
                                <span className="sl-text-secondary font-semibold">
                                  (Khoản {cl.clause_number})
                                </span>
                              </button>

                              {cl.previous_version_text && (
                                <button
                                  type="button"
                                  onClick={() => onOpenInDiff(cl)}
                                  className="text-[11px] font-semibold text-amber-700 dark:text-amber-300 hover:underline inline-flex items-center gap-1 cursor-pointer"
                                >
                                  <FileDiff className="w-3 h-3" />
                                  <span>Sửa đổi bổ sung</span>
                                </button>
                              )}
                            </div>

                            <div
                              onClick={(e) =>
                                handleResultHtmlClick(e, doc.doc_number)
                              }
                              className="text-xs sm:text-sm sl-text-primary leading-relaxed font-serif"
                              dangerouslySetInnerHTML={{
                                __html: highlightKeywordsInHtml(
                                  cl.content_html,
                                  searchedQuery
                                ),
                              }}
                            />
                          </div>
                        ))}

                        {doc.matched_clauses.length > 2 && (
                          <button
                            type="button"
                            onClick={() =>
                              setExpandedDocIds((prev) => ({
                                ...prev,
                                [doc.document_id]: !prev[doc.document_id],
                              }))
                            }
                            className="text-xs sl-text-secondary font-bold hover:underline cursor-pointer"
                          >
                            {isExpanded
                              ? "▲ Thu gọn điều khoản"
                              : `▼ Xem thêm ${
                                  doc.matched_clauses.length - 2
                                } điều khoản liên quan`}
                          </button>
                        )}
                      </div>
                    )}

                    <div className="flex flex-wrap items-center gap-2 pt-1">
                      <button
                        type="button"
                        onClick={() =>
                          onOpenInReader(
                            doc.document_id,
                            doc.matched_clauses[0]?.article_number || 1,
                            doc.matched_clauses[0]?.clause_number || 1
                          )
                        }
                        className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl sl-btn-primary text-xs font-bold shadow-xs cursor-pointer"
                      >
                        <BookOpen className="w-3.5 h-3.5" />
                        <span>Đọc toàn văn</span>
                      </button>

                      <button
                        type="button"
                        onClick={() => void handleOpenPdfModal(doc)}
                        className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl sl-elevated border text-xs font-semibold sl-text-primary hover:border-[#0ea5e9] transition cursor-pointer"
                      >
                        <FileText className="w-3.5 h-3.5 sl-text-secondary" />
                        <span>PDF</span>
                      </button>

                      <button
                        type="button"
                        onClick={() => setLuocDoDoc(doc)}
                        className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl sl-elevated border text-xs font-semibold sl-text-primary hover:border-[#0ea5e9] transition cursor-pointer"
                      >
                        <Network className="w-3.5 h-3.5 sl-text-secondary" />
                        <span>Lược đồ</span>
                      </button>

                      <button
                        type="button"
                        onClick={() => void handleDownloadDocumentFile(doc)}
                        className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl sl-elevated border text-xs font-semibold sl-text-primary hover:border-[#0ea5e9] transition cursor-pointer"
                      >
                        <Download className="w-3.5 h-3.5 sl-text-secondary" />
                        <span>Tải về</span>
                      </button>
                    </div>
                  </div>

                  <div className="md:w-64 shrink-0 sl-elevated rounded-xl border p-3.5 flex flex-col justify-center space-y-2 text-xs">
                    <div className="flex items-center justify-between gap-2 pb-1.5 border-b sl-border">
                      <span className="sl-text-muted">Trạng thái:</span>
                      {renderStatusBadge(doc.status, doc.effective_date)}
                    </div>
                    <div className="flex items-center justify-between gap-2">
                      <span className="sl-text-muted">Ngày ban hành:</span>
                      <span className="sl-text-primary font-bold font-mono">
                        {formatDateVN(doc.issued_date)}
                      </span>
                    </div>
                    <div className="flex items-center justify-between gap-2">
                      <span className="sl-text-muted">Ngày hiệu lực:</span>
                      <span className="sl-text-secondary font-bold font-mono">
                        {formatDateVN(doc.effective_date)}
                      </span>
                    </div>
                    {doc.expiration_date && (
                      <div className="flex items-center justify-between gap-2">
                        <span className="sl-text-muted">Ngày hết hiệu lực:</span>
                        <span className="text-rose-600 dark:text-rose-300 font-bold font-mono">
                          {formatDateVN(doc.expiration_date)}
                        </span>
                      </div>
                    )}
                    <div className="flex items-center justify-between gap-2 pt-1.5 border-t sl-border">
                      <span className="sl-text-muted shrink-0">Người ký:</span>
                      <span
                        className="sl-text-primary font-bold truncate text-right"
                        title={getDocumentSignerDisplay(doc)}
                      >
                        {getDocumentSignerDisplay(doc)}
                      </span>
                    </div>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      ) : (
        <div className="space-y-3.5">
          {paginatedClauses.map((item, index) => (
            <div
              key={item.clause_id}
              className="sl-surface rounded-2xl border p-5 space-y-3 transition"
            >
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="inline-flex items-center justify-center w-6 h-6 rounded-full bg-[#075985] text-[#bae6fd] text-xs font-bold">
                      #{(safeCurrentPage - 1) * pageSize + index + 1}
                    </span>
                    <span className="px-2.5 py-0.5 rounded-lg bg-[#075985] text-[#bae6fd] font-bold text-xs">
                      {item.doc_number}
                    </span>
                    <span className="px-2.5 py-0.5 rounded-lg sl-badge-ice font-bold text-xs">
                      {item.doc_type}
                    </span>
                    {item.issuing_body && (
                      <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-lg sl-muted-box border sl-text-secondary text-xs">
                        <Landmark className="w-3 h-3" />
                        {item.issuing_body}
                      </span>
                    )}
                    {renderStatusBadge(item.status, item.effective_date)}
                  </div>
                  <h3 className="text-base sm:text-lg font-bold sl-text-primary pt-1">
                    Điều {item.article_number}.{" "}
                    {highlightKeywordsInPlainText(
                      item.article_title,
                      searchedQuery
                    )}{" "}
                    <span className="sl-text-secondary font-semibold">
                      (Khoản {item.clause_number})
                    </span>
                  </h3>
                  <p className="text-xs sl-text-muted">
                    {highlightKeywordsInPlainText(item.doc_title, searchedQuery)}
                    {item.chapter_number
                      ? ` • ${item.chapter_number}: ${item.chapter_title}`
                      : ""}
                  </p>
                </div>
              </div>

              <div
                onClick={(e) => handleResultHtmlClick(e, item.doc_number)}
                className="p-4 rounded-xl sl-elevated border sl-text-primary text-sm leading-relaxed font-serif"
                dangerouslySetInnerHTML={{
                  __html: highlightKeywordsInHtml(
                    item.content_html,
                    searchedQuery
                  ),
                }}
              />

              <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                <div className="text-xs sl-text-muted">
                  Ban hành: {formatDateVN(item.issued_date)} • Hiệu lực:{" "}
                  {formatDateVN(item.effective_date)}
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  {item.previous_version_text && (
                    <button
                      type="button"
                      onClick={() => onOpenInDiff(item)}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-bold sl-badge-ice cursor-pointer"
                    >
                      <FileDiff className="w-3.5 h-3.5" />
                      <span>Sửa đổi bổ sung</span>
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={() =>
                      onOpenInReader(
                        item.document_id,
                        item.article_number,
                        item.clause_number
                      )
                    }
                    className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl text-xs font-bold sl-btn-primary cursor-pointer"
                  >
                    <BookOpen className="w-3.5 h-3.5" />
                    <span>Đọc toàn văn</span>
                  </button>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* PHÂN TRANG */}
      {totalItemsCount > 0 && (
        <div className="flex flex-wrap items-center justify-center gap-1.5 pt-2 pb-2">
          <button
            type="button"
            disabled={safeCurrentPage <= 1}
            onClick={() => setCurrentPage((p) => Math.max(1, p - 1))}
            className="inline-flex items-center gap-1 px-3 py-1.5 rounded-xl text-xs font-semibold sl-text-secondary disabled:opacity-40 cursor-pointer"
          >
            <ChevronLeft className="w-4 h-4" />
            <span>Trang trước</span>
          </button>

          {pageItems.map((item) =>
            typeof item === "number" ? (
              <button
                key={item}
                type="button"
                onClick={() => setCurrentPage(item)}
                className={`min-w-8 h-8 px-2.5 rounded-xl text-xs font-bold transition cursor-pointer ${
                  item === safeCurrentPage
                    ? "bg-[#075985] text-[#bae6fd] shadow-xs"
                    : "sl-elevated border sl-text-primary"
                }`}
              >
                {item}
              </button>
            ) : (
              <span
                key={item}
                className="px-1.5 h-8 inline-flex items-center justify-center text-xs font-bold sl-text-muted select-none"
                aria-hidden="true"
              >
                ...
              </span>
            )
          )}

          <button
            type="button"
            disabled={safeCurrentPage >= totalPages}
            onClick={() =>
              setCurrentPage((p) => Math.min(totalPages, p + 1))
            }
            className="inline-flex items-center gap-1 px-3 py-1.5 rounded-xl text-xs font-semibold sl-text-secondary disabled:opacity-40 cursor-pointer"
          >
            <span>Trang sau</span>
            <ChevronRight className="w-4 h-4" />
          </button>
        </div>
      )}
        </div>
      </div>

      {/* MODAL LƯỢC ĐỒ */}
      {luocDoDoc && (
        <div className="fixed inset-0 z-50 bg-[#082f49]/75 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="sl-surface border rounded-2xl max-w-4xl w-full max-h-[90vh] overflow-y-auto shadow-2xl">
            <div className="sticky top-0 bg-[#075985] text-white px-6 py-4 border-b border-[#bae6fd]/25 flex items-center justify-between">
              <div className="flex items-center gap-2.5">
                <Network className="w-5 h-5 text-[#bae6fd]" />
                <div>
                  <h3 className="text-base font-bold text-white">
                    Lược đồ Quan hệ Hiệu lực & Thuộc tính Văn bản
                  </h3>
                  <p className="text-xs text-[#bae6fd]/85">
                    Số hiệu: {luocDoDoc.doc_number} • {luocDoDoc.doc_type}
                  </p>
                </div>
              </div>
              <button
                type="button"
                onClick={() => setLuocDoDoc(null)}
                className="p-1.5 rounded-lg hover:bg-[#082f49]/40 text-[#bae6fd] cursor-pointer"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="p-6 space-y-6">
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4 items-stretch">
                <div className="sl-elevated border rounded-xl p-4 space-y-2">
                  <div className="text-xs font-bold uppercase text-rose-600 dark:text-rose-400">
                    1. Văn bản bị thay thế / hết hiệu lực
                  </div>
                  {luocDoDoc.replaced_documents.length > 0 ? (
                    <div className="space-y-1.5">
                      {luocDoDoc.replaced_documents.map((rep) => (
                        <button
                          key={rep}
                          type="button"
                          onClick={() => {
                            setLuocDoDoc(null);
                            setQuery(rep);
                            void executeSearch(rep);
                          }}
                          className="block w-full text-left px-3 py-2 rounded-lg bg-rose-500/10 border border-rose-500/30 text-xs sl-text-primary font-semibold cursor-pointer"
                        >
                          {rep} (Đã bị thay thế)
                        </button>
                      ))}
                    </div>
                  ) : (
                    <p className="text-xs sl-text-muted italic">
                      Không có văn bản bị thay thế trực tiếp.
                    </p>
                  )}
                </div>

                <div className="bg-[#075985] text-white border-2 border-[#bae6fd] rounded-xl p-4 space-y-2 flex flex-col justify-center">
                  <div className="text-xs font-bold uppercase text-[#bae6fd]">
                    2. Văn bản đang xem
                  </div>
                  <div className="text-sm font-bold">{luocDoDoc.doc_title}</div>
                  <div className="text-xs text-[#bae6fd]">
                    Số ký hiệu: <b>{luocDoDoc.doc_number}</b>
                  </div>
                  <div className="text-xs pt-1">
                    {renderStatusBadge(
                      luocDoDoc.status,
                      luocDoDoc.effective_date
                    )}
                  </div>
                </div>

                <div className="sl-elevated border rounded-xl p-4 space-y-2">
                  <div className="text-xs font-bold uppercase text-emerald-700 dark:text-emerald-400">
                    3. Văn bản dẫn chiếu
                  </div>
                  {luocDoDoc.related_documents.length > 0 ? (
                    <div className="space-y-1.5">
                      {luocDoDoc.related_documents.map((rel) => (
                        <button
                          key={rel}
                          type="button"
                          onClick={() => {
                            setLuocDoDoc(null);
                            setQuery(rel);
                            void executeSearch(rel);
                          }}
                          className="block w-full text-left px-3 py-2 rounded-lg sl-badge-ice text-xs font-semibold cursor-pointer"
                        >
                          Tra cứu văn bản {rel} →
                        </button>
                      ))}
                    </div>
                  ) : (
                    <p className="text-xs sl-text-muted italic">
                      Chưa ghi nhận văn bản dẫn chiếu trực tiếp.
                    </p>
                  )}
                </div>
              </div>

              <div className="sl-elevated border rounded-xl overflow-hidden">
                <div className="bg-[#075985] text-[#bae6fd] px-4 py-2.5 text-xs font-bold uppercase">
                  Thông tin thuộc tính pháp lý của văn bản
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 divide-y sm:divide-y-0 sm:divide-x sl-border text-xs">
                  <div className="p-4 space-y-2.5">
                    <div className="flex justify-between gap-2">
                      <span className="sl-text-muted">Số ký hiệu:</span>
                      <span className="font-bold sl-text-primary">
                        {luocDoDoc.doc_number}
                      </span>
                    </div>
                    <div className="flex justify-between gap-2">
                      <span className="sl-text-muted">Loại văn bản:</span>
                      <span className="font-semibold sl-text-primary">
                        {luocDoDoc.doc_type}
                      </span>
                    </div>
                    <div className="flex justify-between gap-2">
                      <span className="sl-text-muted">Lĩnh vực:</span>
                      <span className="font-semibold sl-text-primary">
                        {luocDoDoc.field_sector || "Tổng hợp"}
                      </span>
                    </div>
                    <div className="flex justify-between gap-2">
                      <span className="sl-text-muted">Cơ quan ban hành:</span>
                      <span className="font-semibold sl-text-primary text-right">
                        {luocDoDoc.issuing_body}
                      </span>
                    </div>
                    <div className="flex justify-between gap-2">
                      <span className="sl-text-muted">Người ký:</span>
                      <span className="font-semibold sl-text-primary">
                        {getDocumentSignerDisplay(luocDoDoc)}
                      </span>
                    </div>
                  </div>

                  <div className="p-4 space-y-2.5">
                    <div className="flex justify-between gap-2">
                      <span className="sl-text-muted">Ngày ban hành:</span>
                      <span className="font-semibold sl-text-primary">
                        {formatDateVN(luocDoDoc.issued_date)}
                      </span>
                    </div>
                    <div className="flex justify-between gap-2">
                      <span className="sl-text-muted">Ngày có hiệu lực:</span>
                      <span className="font-semibold sl-text-primary">
                        {formatDateVN(luocDoDoc.effective_date)}
                      </span>
                    </div>
                    <div className="flex justify-between gap-2">
                      <span className="sl-text-muted">Ngày hết hiệu lực:</span>
                      <span className="font-semibold sl-text-primary">
                        {formatDateVN(luocDoDoc.expiration_date)}
                      </span>
                    </div>
                    <div className="flex justify-between gap-2">
                      <span className="sl-text-muted">Nguồn thu thập:</span>
                      <span className="font-semibold sl-text-primary">
                        {luocDoDoc.gazette_number || "CSDL Quốc gia"}
                      </span>
                    </div>
                    <div className="flex justify-between gap-2">
                      <span className="sl-text-muted">Tình trạng:</span>
                      {renderStatusBadge(
                        luocDoDoc.status,
                        luocDoDoc.effective_date
                      )}
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* MODAL BẢN IN PDF */}
      {pdfModalState.open && pdfModalState.doc && (
        <div className="fixed inset-0 z-50 bg-[#082f49]/80 flex items-center justify-center p-4">
          <div className="bg-white text-slate-900 rounded-2xl max-w-4xl w-full max-h-[92vh] flex flex-col overflow-hidden shadow-2xl">
            <div className="bg-[#075985] text-white px-6 py-3.5 flex items-center justify-between">
              <div className="flex items-center gap-2.5">
                <FileText className="w-5 h-5 text-[#bae6fd]" />
                <div className="text-sm font-bold">
                  Bản in Văn bản Pháp luật — {pdfModalState.doc.doc_number}
                </div>
              </div>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => window.print()}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[#bae6fd] text-[#082f49] text-xs font-bold cursor-pointer"
                >
                  <Printer className="w-3.5 h-3.5" />
                  <span>In / Lưu PDF</span>
                </button>
                {pdfModalState.doc.source_url && (
                  <a
                    href={pdfModalState.doc.source_url}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[#082f49]/55 text-[#bae6fd] text-xs font-semibold border border-[#bae6fd]/30"
                  >
                    <ExternalLink className="w-3.5 h-3.5" />
                    <span>Nguồn đối chiếu</span>
                  </a>
                )}
                <button
                  type="button"
                  onClick={() =>
                    setPdfModalState({
                      open: false,
                      loading: false,
                      doc: null,
                      detail: null,
                    })
                  }
                  className="p-1.5 rounded-lg hover:bg-[#082f49]/40 text-[#bae6fd] cursor-pointer"
                >
                  <X className="w-5 h-5" />
                </button>
              </div>
            </div>

            <div className="p-8 overflow-y-auto space-y-6 font-serif bg-slate-100 flex-1">
              <div className="max-w-3xl mx-auto bg-white shadow-md border border-slate-300 p-8 sm:p-12 space-y-6">
                <div className="grid grid-cols-2 gap-4 text-center text-xs sm:text-sm">
                  <div className="space-y-1">
                    <div className="font-bold uppercase">
                      {pdfModalState.doc.issuing_body || "CƠ QUAN BAN HÀNH"}
                    </div>
                    <div className="w-24 h-px bg-slate-800 mx-auto" />
                    <div>Số: {pdfModalState.doc.doc_number}</div>
                  </div>
                  <div className="space-y-1">
                    <div className="font-bold uppercase">
                      CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM
                    </div>
                    <div className="font-bold">Độc lập - Tự do - Hạnh phúc</div>
                    <div className="w-36 h-px bg-slate-800 mx-auto" />
                    <div className="italic text-xs pt-1">
                      Ngày ban hành:{" "}
                      {formatDateVN(pdfModalState.doc.issued_date)}
                    </div>
                  </div>
                </div>

                <div className="text-center space-y-2 pt-2">
                  <div className="text-base sm:text-lg font-bold uppercase">
                    {pdfModalState.doc.doc_type}
                  </div>
                  <div className="text-sm sm:text-base font-bold">
                    {pdfModalState.doc.doc_title}
                  </div>
                </div>

                {pdfModalState.loading ? (
                  <div className="py-12 flex flex-col items-center justify-center gap-2 text-slate-500 font-sans">
                    <Loader2 className="w-6 h-6 animate-spin text-[#0ea5e9]" />
                    <span className="text-xs">
                      Đang dựng bản in toàn văn...
                    </span>
                  </div>
                ) : pdfModalState.detail ? (
                  <div className="space-y-4 text-sm leading-relaxed text-justify">
                    {pdfModalState.detail.flat_clauses.map((c) => (
                      <div key={c.id} className="space-y-1">
                        <div className="font-bold">
                          Điều {c.article_number}. {c.article_title} (Khoản{" "}
                          {c.clause_number})
                        </div>
                        <div>{c.content_raw}</div>
                      </div>
                    ))}
                  </div>
                ) : (
                  <div className="text-sm text-slate-600">
                    {pdfModalState.doc.doc_summary}
                  </div>
                )}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* POPUP XEM NHANH ĐIỀU KHOẢN DẪN CHIẾU CÓ MŨI TÊN CHỈ TRỰC TIẾP CẠNH ĐIỀU KHOẢN */}
      {floatingRef.visible && (
        <div
          ref={popoverRef}
          style={{
            top: `${floatingRef.top}px`,
            left: `${floatingRef.left}px`,
          }}
          className="fixed z-50 w-[380px] max-w-[92vw] sl-surface rounded-2xl shadow-2xl border-2 border-[#075985] dark:border-[#bae6fd] transition-all duration-150"
        >
          {floatingRef.placement === "right" && (
            <div
              style={{ top: `${floatingRef.arrowOffset - 7}px` }}
              className="absolute -left-[9px] w-4 h-4 rotate-45 bg-[#075985] border-l-2 border-b-2 border-[#075985] dark:border-[#bae6fd]"
            />
          )}
          {floatingRef.placement === "left" && (
            <div
              style={{ top: `${floatingRef.arrowOffset - 7}px` }}
              className="absolute -right-[9px] w-4 h-4 rotate-45 bg-[#075985] border-r-2 border-t-2 border-[#075985] dark:border-[#bae6fd]"
            />
          )}
          {floatingRef.placement === "bottom" && (
            <div
              style={{ left: `${floatingRef.arrowOffset - 7}px` }}
              className="absolute -top-[9px] w-4 h-4 rotate-45 bg-[#075985] border-l-2 border-t-2 border-[#075985] dark:border-[#bae6fd]"
            />
          )}
          {floatingRef.placement === "top" && (
            <div
              style={{ left: `${floatingRef.arrowOffset - 7}px` }}
              className="absolute -bottom-[9px] w-4 h-4 rotate-45 sl-surface border-r-2 border-b-2 border-[#075985] dark:border-[#bae6fd]"
            />
          )}

          <div className="relative bg-[#075985] text-white px-4 py-2.5 rounded-t-[14px] flex items-center justify-between gap-2 border-b border-[#bae6fd]/30">
            <div className="flex items-center gap-2">
              <span className="px-2 py-0.5 rounded-md bg-[#bae6fd] text-[#082f49] text-[11px] font-extrabold">
                {floatingRef.clauseNumber
                  ? `Khoản ${floatingRef.clauseNumber} `
                  : ""}
                Điều {floatingRef.articleNumber}
              </span>
              <span className="text-xs font-semibold text-[#bae6fd] truncate max-w-[170px]">
                {floatingRef.docNumber}
              </span>
            </div>
            <button
              type="button"
              onClick={closeFloatingRef}
              className="p-1 rounded-lg hover:bg-[#082f49]/40 text-[#bae6fd] transition cursor-pointer"
              title="Đóng"
            >
              <X className="w-4 h-4" />
            </button>
          </div>

          <div className="p-3.5 max-h-64 overflow-y-auto space-y-2.5">
            {floatingRef.loading ? (
              <div className="py-6 flex flex-col items-center justify-center gap-2 sl-text-muted">
                <Loader2 className="w-5 h-5 animate-spin sl-text-secondary" />
                <span className="text-xs">Đang tải nội dung điều khoản...</span>
              </div>
            ) : floatingRef.error ? (
              <div className="text-xs text-rose-600 bg-rose-500/10 p-3 rounded-xl">
                {floatingRef.error}
              </div>
            ) : floatingRef.data && floatingRef.data.found ? (
              <>
                <div className="border-b sl-border pb-2">
                  <div className="text-xs font-bold sl-text-primary">
                    Điều {floatingRef.data.article_number}.{" "}
                    {floatingRef.data.article_title}
                  </div>
                  <div className="text-[11px] sl-text-muted line-clamp-1">
                    {floatingRef.data.doc_title}
                  </div>
                </div>
                <div className="space-y-2">
                  {floatingRef.data.clauses.map((c) => (
                    <div
                      key={c.id}
                      className="p-2.5 rounded-xl sl-elevated border text-xs sl-text-primary leading-relaxed font-serif"
                    >
                      <span className="font-sans font-bold sl-text-secondary mr-1.5">
                        Khoản {c.clause_number}:
                      </span>
                      <span>{c.content_raw}</span>
                    </div>
                  ))}
                </div>
              </>
            ) : (
              <div className="text-xs sl-text-muted sl-elevated p-3 rounded-xl">
                {floatingRef.data?.message ||
                  "Không tìm thấy điều khoản dẫn chiếu."}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
};

const FilterChip: React.FC<{ label: string; onRemove: () => void }> = ({
  label,
  onRemove,
}) => (
  <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-[#075985] text-[#bae6fd] text-xs font-bold">
    <span>{label}</span>
    <button
      type="button"
      onClick={onRemove}
      className="hover:opacity-75 cursor-pointer"
      title={`Bỏ lọc ${label}`}
    >
      <X className="w-3 h-3" />
    </button>
  </span>
);
