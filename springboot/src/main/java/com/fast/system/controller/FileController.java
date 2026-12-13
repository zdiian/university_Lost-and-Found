package com.fast.system.controller;

import com.fast.system.domain.AjaxResult;
import com.fast.system.utils.Uploads;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.multipart.MultipartFile;

import java.io.IOException;
import java.util.HashMap;
import java.util.Map;

@RestController
@RequestMapping("/file")
public class FileController extends BaseController {
    @PostMapping("/upload")
    public AjaxResult uploadFile(@RequestParam("file") MultipartFile file) throws IOException {
        String name = Uploads.save(file, false);
        String url = "/profile/upload/" + name;
        Map<String, Object> result = new HashMap<>();
        result.put("url", url);
        result.put("fileName", url);
        result.put("newFileName", name);
        result.put("originalFilename", file.getOriginalFilename());
        return AjaxResult.success(result);
    }
}
