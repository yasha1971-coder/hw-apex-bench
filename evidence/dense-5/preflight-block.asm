
bench-heavy:     file format elf64-x86-64


Disassembly of section .init:

Disassembly of section .plt:

Disassembly of section .text:

0000000000409df0 <heavy_probe::decode_block(heavy_probe::Cursor&, heavy_probe::Entry const*, unsigned long const*, unsigned char const*, unsigned char const*, unsigned char const*, unsigned char*, unsigned char const*)>:
  409df0:	f3 0f 1e fa          	endbr64
  409df4:	4c 8d 54 24 08       	lea    r10,[rsp+0x8]
  409df9:	48 83 e4 e0          	and    rsp,0xffffffffffffffe0
  409dfd:	41 ff 72 f8          	push   QWORD PTR [r10-0x8]
  409e01:	55                   	push   rbp
  409e02:	48 89 e5             	mov    rbp,rsp
  409e05:	41 57                	push   r15
  409e07:	4d 89 cf             	mov    r15,r9
  409e0a:	41 56                	push   r14
  409e0c:	49 89 ce             	mov    r14,rcx
  409e0f:	41 55                	push   r13
  409e11:	4d 89 c5             	mov    r13,r8
  409e14:	41 54                	push   r12
  409e16:	41 52                	push   r10
  409e18:	53                   	push   rbx
  409e19:	48 89 fb             	mov    rbx,rdi
  409e1c:	48 83 ec 60          	sub    rsp,0x60
  409e20:	49 8b 02             	mov    rax,QWORD PTR [r10]
  409e23:	48 89 75 b8          	mov    QWORD PTR [rbp-0x48],rsi
  409e27:	48 89 55 c0          	mov    QWORD PTR [rbp-0x40],rdx
  409e2b:	48 89 45 c8          	mov    QWORD PTR [rbp-0x38],rax
  409e2f:	49 8b 42 08          	mov    rax,QWORD PTR [r10+0x8]
  409e33:	48 89 45 80          	mov    QWORD PTR [rbp-0x80],rax
  409e37:	4c 8d 60 e0          	lea    r12,[rax-0x20]
  409e3b:	0f 1f 44 00 00       	nop    DWORD PTR [rax+rax*1+0x0]
  409e40:	48 8b 0b             	mov    rcx,QWORD PTR [rbx]
  409e43:	4c 39 f1             	cmp    rcx,r14
  409e46:	0f 83 d4 04 00 00    	jae    40a320 <heavy_probe::decode_block(heavy_probe::Cursor&, heavy_probe::Entry const*, unsigned long const*, unsigned char const*, unsigned char const*, unsigned char const*, unsigned char*, unsigned char const*)+0x530>
  409e4c:	48 8b 7b 18          	mov    rdi,QWORD PTR [rbx+0x18]
  409e50:	4c 39 e7             	cmp    rdi,r12
  409e53:	0f 87 4d 02 00 00    	ja     40a0a6 <heavy_probe::decode_block(heavy_probe::Cursor&, heavy_probe::Entry const*, unsigned long const*, unsigned char const*, unsigned char const*, unsigned char const*, unsigned char*, unsigned char const*)+0x2b6>
  409e59:	4c 89 f0             	mov    rax,r14
  409e5c:	48 8b 73 08          	mov    rsi,QWORD PTR [rbx+0x8]
  409e60:	4d 89 eb             	mov    r11,r13
  409e63:	4c 8b 43 10          	mov    r8,QWORD PTR [rbx+0x10]
  409e67:	48 29 c8             	sub    rax,rcx
  409e6a:	4c 8d 50 03          	lea    r10,[rax+0x3]
  409e6e:	4c 0f 49 d0          	cmovns r10,rax
  409e72:	49 29 f3             	sub    r11,rsi
  409e75:	48 b8 ab aa aa aa aa 	movabs rax,0x2aaaaaaaaaaaaaab
  409e7c:	aa aa 2a
  409e7f:	49 f7 eb             	imul   r11
  409e82:	49 c1 fb 3f          	sar    r11,0x3f
  409e86:	49 c1 fa 02          	sar    r10,0x2
  409e8a:	48 d1 fa             	sar    rdx,1
  409e8d:	49 89 d1             	mov    r9,rdx
  409e90:	4c 89 fa             	mov    rdx,r15
  409e93:	4d 29 d9             	sub    r9,r11
  409e96:	4d 39 ca             	cmp    r10,r9
  409e99:	4d 0f 4e ca          	cmovle r9,r10
  409e9d:	4c 29 c2             	sub    rdx,r8
  409ea0:	4d 89 e2             	mov    r10,r12
  409ea3:	48 8d 42 3f          	lea    rax,[rdx+0x3f]
  409ea7:	48 0f 49 c2          	cmovns rax,rdx
  409eab:	48 c1 f8 06          	sar    rax,0x6
  409eaf:	49 39 c1             	cmp    r9,rax
  409eb2:	4c 0f 4f c8          	cmovg  r9,rax
  409eb6:	49 29 fa             	sub    r10,rdi
  409eb9:	48 b8 ab aa aa aa aa 	movabs rax,0x2aaaaaaaaaaaaaab
  409ec0:	aa aa 2a
  409ec3:	49 f7 ea             	imul   r10
  409ec6:	49 c1 fa 3f          	sar    r10,0x3f
  409eca:	48 c1 fa 05          	sar    rdx,0x5
  409ece:	4c 29 d2             	sub    rdx,r10
  409ed1:	49 39 d1             	cmp    r9,rdx
  409ed4:	4c 0f 4f ca          	cmovg  r9,rdx
  409ed8:	48 89 fa             	mov    rdx,rdi
  409edb:	48 2b 55 c8          	sub    rdx,QWORD PTR [rbp-0x38]
  409edf:	4e 8d 1c 89          	lea    r11,[rcx+r9*4]
  409ee3:	48 81 fa 1f 00 00 01 	cmp    rdx,0x100001f
  409eea:	76 0e                	jbe    409efa <heavy_probe::decode_block(heavy_probe::Cursor&, heavy_probe::Entry const*, unsigned long const*, unsigned char const*, unsigned char const*, unsigned char const*, unsigned char*, unsigned char const*)+0x10a>
  409eec:	8b 43 20             	mov    eax,DWORD PTR [rbx+0x20]
  409eef:	3d 20 00 00 01       	cmp    eax,0x1000020
  409ef4:	0f 86 c6 01 00 00    	jbe    40a0c0 <heavy_probe::decode_block(heavy_probe::Cursor&, heavy_probe::Entry const*, unsigned long const*, unsigned char const*, unsigned char const*, unsigned char const*, unsigned char*, unsigned char const*)+0x2d0>
  409efa:	4c 39 d9             	cmp    rcx,r11
  409efd:	0f 83 71 01 00 00    	jae    40a074 <heavy_probe::decode_block(heavy_probe::Cursor&, heavy_probe::Entry const*, unsigned long const*, unsigned char const*, unsigned char const*, unsigned char const*, unsigned char*, unsigned char const*)+0x284>
  409f03:	4c 89 5d b0          	mov    QWORD PTR [rbp-0x50],r11
  409f07:	0f b6 01             	movzx  eax,BYTE PTR [rcx]
  409f0a:	48 8b 7d c0          	mov    rdi,QWORD PTR [rbp-0x40]
  409f0e:	48 8b 3c c7          	mov    rdi,QWORD PTR [rdi+rax*8]
  409f12:	48 89 f8             	mov    rax,rdi
  409f15:	48 c1 e8 20          	shr    rax,0x20
  409f19:	a9 00 00 02 00       	test   eax,0x20000
  409f1e:	0f 84 44 01 00 00    	je     40a068 <heavy_probe::decode_block(heavy_probe::Cursor&, heavy_probe::Entry const*, unsigned long const*, unsigned char const*, unsigned char const*, unsigned char const*, unsigned char*, unsigned char const*)+0x278>
  409f24:	44 8b 06             	mov    r8d,DWORD PTR [rsi]
  409f27:	a9 00 00 01 00       	test   eax,0x10000
  409f2c:	0f 85 be 03 00 00    	jne    40a2f0 <heavy_probe::decode_block(heavy_probe::Cursor&, heavy_probe::Entry const*, unsigned long const*, unsigned char const*, unsigned char const*, unsigned char const*, unsigned char*, unsigned char const*)+0x500>
  409f32:	41 21 f8             	and    r8d,edi
  409f35:	45 8d 50 21          	lea    r10d,[r8+0x21]
  409f39:	45 89 d0             	mov    r8d,r10d
  409f3c:	4c 39 c2             	cmp    rdx,r8
  409f3f:	0f 82 23 01 00 00    	jb     40a068 <heavy_probe::decode_block(heavy_probe::Cursor&, heavy_probe::Entry const*, unsigned long const*, unsigned char const*, unsigned char const*, unsigned char const*, unsigned char*, unsigned char const*)+0x278>
  409f45:	48 8b 7b 10          	mov    rdi,QWORD PTR [rbx+0x10]
  409f49:	48 8b 73 18          	mov    rsi,QWORD PTR [rbx+0x18]
  409f4d:	44 0f b6 c8          	movzx  r9d,al
  409f51:	c5 fa 6f 07          	vmovdqu xmm0,XMMWORD PTR [rdi]
  409f55:	4c 89 c7             	mov    rdi,r8
  409f58:	4a 8d 0c 0e          	lea    rcx,[rsi+r9*1]
  409f5c:	48 f7 df             	neg    rdi
  409f5f:	c5 fa 7f 06          	vmovdqu XMMWORD PTR [rsi],xmm0
  409f63:	c5 fe 6f 14 39       	vmovdqu ymm2,YMMWORD PTR [rcx+rdi*1]
  409f68:	48 89 c6             	mov    rsi,rax
  409f6b:	0f b6 c4             	movzx  eax,ah
  409f6e:	48 89 7d 88          	mov    QWORD PTR [rbp-0x78],rdi
  409f72:	48 c1 ee 18          	shr    rsi,0x18
  409f76:	c5 fe 7f 11          	vmovdqu YMMWORD PTR [rcx],ymm2
  409f7a:	48 8b 3b             	mov    rdi,QWORD PTR [rbx]
  409f7d:	4c 03 4b 10          	add    r9,QWORD PTR [rbx+0x10]
  409f81:	48 03 73 08          	add    rsi,QWORD PTR [rbx+0x8]
  409f85:	48 03 43 18          	add    rax,QWORD PTR [rbx+0x18]
  409f89:	c4 c1 f9 6e e1       	vmovq  xmm4,r9
  409f8e:	44 89 53 20          	mov    DWORD PTR [rbx+0x20],r10d
  409f92:	48 8d 4f 01          	lea    rcx,[rdi+0x1]
  409f96:	c4 e3 d9 22 c8 01    	vpinsrq xmm1,xmm4,rax,0x1
  409f9c:	c5 fd 7f 55 90       	vmovdqa YMMWORD PTR [rbp-0x70],ymm2
  409fa1:	c4 e1 f9 6e e9       	vmovq  xmm5,rcx
  409fa6:	4c 89 4d 90          	mov    QWORD PTR [rbp-0x70],r9
  409faa:	4c 8b 4d c0          	mov    r9,QWORD PTR [rbp-0x40]
  409fae:	c4 e3 d1 22 c6 01    	vpinsrq xmm0,xmm5,rsi,0x1
  409fb4:	c4 e3 7d 38 c1 01    	vinserti128 ymm0,ymm0,xmm1,0x1
  409fba:	c5 fe 7f 03          	vmovdqu YMMWORD PTR [rbx],ymm0
  409fbe:	0f b6 7f 01          	movzx  edi,BYTE PTR [rdi+0x1]
  409fc2:	4d 8b 0c f9          	mov    r9,QWORD PTR [r9+rdi*8]
  409fc6:	4c 89 cf             	mov    rdi,r9
  409fc9:	48 c1 ef 20          	shr    rdi,0x20
  409fcd:	f7 c7 00 00 02 00    	test   edi,0x20000
  409fd3:	0f 84 8f 00 00 00    	je     40a068 <heavy_probe::decode_block(heavy_probe::Cursor&, heavy_probe::Entry const*, unsigned long const*, unsigned char const*, unsigned char const*, unsigned char const*, unsigned char*, unsigned char const*)+0x278>
  409fd9:	44 8b 1e             	mov    r11d,DWORD PTR [rsi]
  409fdc:	f7 c7 00 00 01 00    	test   edi,0x10000
  409fe2:	0f 84 11 03 00 00    	je     40a2f9 <heavy_probe::decode_block(heavy_probe::Cursor&, heavy_probe::Entry const*, unsigned long const*, unsigned char const*, unsigned char const*, unsigned char const*, unsigned char*, unsigned char const*)+0x509>
  409fe8:	48 8b 75 90          	mov    rsi,QWORD PTR [rbp-0x70]
  409fec:	44 0f b6 cf          	movzx  r9d,dil
  409ff0:	4a 8d 0c 08          	lea    rcx,[rax+r9*1]
  409ff4:	c5 fa 6f 36          	vmovdqu xmm6,XMMWORD PTR [rsi]
  409ff8:	48 89 fe             	mov    rsi,rdi
  409ffb:	48 c1 ee 18          	shr    rsi,0x18
  409fff:	c5 fa 7f 30          	vmovdqu XMMWORD PTR [rax],xmm6
  40a003:	48 8b 45 88          	mov    rax,QWORD PTR [rbp-0x78]
  40a007:	c5 fe 6f 3c 01       	vmovdqu ymm7,YMMWORD PTR [rcx+rax*1]
  40a00c:	48 89 f8             	mov    rax,rdi
  40a00f:	0f b6 fc             	movzx  edi,ah
  40a012:	c5 fe 7f 39          	vmovdqu YMMWORD PTR [rcx],ymm7
  40a016:	4c 8b 1b             	mov    r11,QWORD PTR [rbx]
  40a019:	48 03 73 08          	add    rsi,QWORD PTR [rbx+0x8]
  40a01d:	4c 03 4b 10          	add    r9,QWORD PTR [rbx+0x10]
  40a021:	48 03 7b 18          	add    rdi,QWORD PTR [rbx+0x18]
  40a025:	48 89 73 08          	mov    QWORD PTR [rbx+0x8],rsi
  40a029:	49 8d 4b 01          	lea    rcx,[r11+0x1]
  40a02d:	4c 89 4b 10          	mov    QWORD PTR [rbx+0x10],r9
  40a031:	48 89 0b             	mov    QWORD PTR [rbx],rcx
  40a034:	48 89 7b 18          	mov    QWORD PTR [rbx+0x18],rdi
  40a038:	44 89 53 20          	mov    DWORD PTR [rbx+0x20],r10d
  40a03c:	41 0f b6 43 01       	movzx  eax,BYTE PTR [r11+0x1]
  40a041:	4c 8b 5d c0          	mov    r11,QWORD PTR [rbp-0x40]
  40a045:	49 8b 04 c3          	mov    rax,QWORD PTR [r11+rax*8]
  40a049:	49 89 c3             	mov    r11,rax
  40a04c:	48 89 45 90          	mov    QWORD PTR [rbp-0x70],rax
  40a050:	49 c1 eb 20          	shr    r11,0x20
  40a054:	41 f7 c3 00 00 02 00 	test   r11d,0x20000
  40a05b:	0f 85 0b 03 00 00    	jne    40a36c <heavy_probe::decode_block(heavy_probe::Cursor&, heavy_probe::Entry const*, unsigned long const*, unsigned char const*, unsigned char const*, unsigned char const*, unsigned char*, unsigned char const*)+0x57c>
  40a061:	0f 1f 80 00 00 00 00 	nop    DWORD PTR [rax+0x0]
  40a068:	49 39 ce             	cmp    r14,rcx
  40a06b:	0f 84 f3 02 00 00    	je     40a364 <heavy_probe::decode_block(heavy_probe::Cursor&, heavy_probe::Entry const*, unsigned long const*, unsigned char const*, unsigned char const*, unsigned char const*, unsigned char*, unsigned char const*)+0x574>
  40a071:	c5 f8 77             	vzeroupper
  40a074:	0f b6 01             	movzx  eax,BYTE PTR [rcx]
  40a077:	48 8b 75 b8          	mov    rsi,QWORD PTR [rbp-0x48]
  40a07b:	4d 89 f9             	mov    r9,r15
  40a07e:	4d 89 e8             	mov    r8,r13
  40a081:	48 89 df             	mov    rdi,rbx
  40a084:	48 8d 04 c6          	lea    rax,[rsi+rax*8]
  40a088:	0f b6 48 06          	movzx  ecx,BYTE PTR [rax+0x6]
  40a08c:	0f b7 50 04          	movzx  edx,WORD PTR [rax+0x4]
  40a090:	41 54                	push   r12
  40a092:	ff 75 c8             	push   QWORD PTR [rbp-0x38]
  40a095:	8b 30                	mov    esi,DWORD PTR [rax]
  40a097:	e8 94 f6 ff ff       	call   409730 <heavy_probe::exact(heavy_probe::Cursor&, heavy_probe::Entry, unsigned char const*, unsigned char const*, unsigned char*, unsigned char const*) [clone .isra.0]>
  40a09c:	5a                   	pop    rdx
  40a09d:	59                   	pop    rcx
  40a09e:	84 c0                	test   al,al
  40a0a0:	0f 85 9a fd ff ff    	jne    409e40 <heavy_probe::decode_block(heavy_probe::Cursor&, heavy_probe::Entry const*, unsigned long const*, unsigned char const*, unsigned char const*, unsigned char const*, unsigned char*, unsigned char const*)+0x50>
  40a0a6:	31 c0                	xor    eax,eax
  40a0a8:	48 8d 65 d0          	lea    rsp,[rbp-0x30]
  40a0ac:	5b                   	pop    rbx
  40a0ad:	41 5a                	pop    r10
  40a0af:	41 5c                	pop    r12
  40a0b1:	41 5d                	pop    r13
  40a0b3:	41 5e                	pop    r14
  40a0b5:	41 5f                	pop    r15
  40a0b7:	5d                   	pop    rbp
  40a0b8:	49 8d 62 f8          	lea    rsp,[r10-0x8]
  40a0bc:	c3                   	ret
  40a0bd:	0f 1f 00             	nop    DWORD PTR [rax]
  40a0c0:	4c 39 d9             	cmp    rcx,r11
  40a0c3:	73 af                	jae    40a074 <heavy_probe::decode_block(heavy_probe::Cursor&, heavy_probe::Entry const*, unsigned long const*, unsigned char const*, unsigned char const*, unsigned char const*, unsigned char*, unsigned char const*)+0x284>
  40a0c5:	89 45 b0             	mov    DWORD PTR [rbp-0x50],eax
  40a0c8:	0f b6 11             	movzx  edx,BYTE PTR [rcx]
  40a0cb:	48 8b 45 c0          	mov    rax,QWORD PTR [rbp-0x40]
  40a0cf:	4c 8b 0c d0          	mov    r9,QWORD PTR [rax+rdx*8]
  40a0d3:	4c 89 ca             	mov    rdx,r9
  40a0d6:	48 c1 ea 20          	shr    rdx,0x20
  40a0da:	f7 c2 00 00 02 00    	test   edx,0x20000
  40a0e0:	74 86                	je     40a068 <heavy_probe::decode_block(heavy_probe::Cursor&, heavy_probe::Entry const*, unsigned long const*, unsigned char const*, unsigned char const*, unsigned char const*, unsigned char*, unsigned char const*)+0x278>
  40a0e2:	44 23 0e             	and    r9d,DWORD PTR [rsi]
  40a0e5:	f7 c2 00 00 01 00    	test   edx,0x10000
  40a0eb:	c4 c1 7a 6f 30       	vmovdqu xmm6,XMMWORD PTR [r8]
  40a0f0:	44 0f b6 d2          	movzx  r10d,dl
  40a0f4:	41 8d 49 21          	lea    ecx,[r9+0x21]
  40a0f8:	0f 45 4d b0          	cmovne ecx,DWORD PTR [rbp-0x50]
  40a0fc:	c5 fa 7f 37          	vmovdqu XMMWORD PTR [rdi],xmm6
  40a100:	89 ce                	mov    esi,ecx
  40a102:	4a 8d 0c 17          	lea    rcx,[rdi+r10*1]
  40a106:	89 f7                	mov    edi,esi
  40a108:	89 75 b0             	mov    DWORD PTR [rbp-0x50],esi
  40a10b:	48 89 d6             	mov    rsi,rdx
  40a10e:	0f b6 d6             	movzx  edx,dh
  40a111:	48 f7 df             	neg    rdi
  40a114:	48 c1 ee 18          	shr    rsi,0x18
  40a118:	c5 fe 6f 3c 39       	vmovdqu ymm7,YMMWORD PTR [rcx+rdi*1]
  40a11d:	c5 fe 7f 39          	vmovdqu YMMWORD PTR [rcx],ymm7
  40a121:	4c 8b 43 10          	mov    r8,QWORD PTR [rbx+0x10]
  40a125:	4c 8b 0b             	mov    r9,QWORD PTR [rbx]
  40a128:	48 03 73 08          	add    rsi,QWORD PTR [rbx+0x8]
  40a12c:	48 03 53 18          	add    rdx,QWORD PTR [rbx+0x18]
  40a130:	4d 01 d0             	add    r8,r10
  40a133:	44 8b 55 b0          	mov    r10d,DWORD PTR [rbp-0x50]
  40a137:	49 8d 49 01          	lea    rcx,[r9+0x1]
  40a13b:	48 89 73 08          	mov    QWORD PTR [rbx+0x8],rsi
  40a13f:	48 89 0b             	mov    QWORD PTR [rbx],rcx
  40a142:	44 89 53 20          	mov    DWORD PTR [rbx+0x20],r10d
  40a146:	4c 89 43 10          	mov    QWORD PTR [rbx+0x10],r8
  40a14a:	48 89 53 18          	mov    QWORD PTR [rbx+0x18],rdx
  40a14e:	45 0f b6 49 01       	movzx  r9d,BYTE PTR [r9+0x1]
  40a153:	4e 8b 14 c8          	mov    r10,QWORD PTR [rax+r9*8]
  40a157:	4d 89 d1             	mov    r9,r10
  40a15a:	49 c1 e9 20          	shr    r9,0x20
  40a15e:	41 f7 c1 00 00 02 00 	test   r9d,0x20000
  40a165:	0f 84 fd fe ff ff    	je     40a068 <heavy_probe::decode_block(heavy_probe::Cursor&, heavy_probe::Entry const*, unsigned long const*, unsigned char const*, unsigned char const*, unsigned char const*, unsigned char*, unsigned char const*)+0x278>
  40a16b:	8b 0e                	mov    ecx,DWORD PTR [rsi]
  40a16d:	41 f7 c1 00 00 01 00 	test   r9d,0x10000
  40a174:	75 0c                	jne    40a182 <heavy_probe::decode_block(heavy_probe::Cursor&, heavy_probe::Entry const*, unsigned long const*, unsigned char const*, unsigned char const*, unsigned char const*, unsigned char*, unsigned char const*)+0x392>
  40a176:	44 21 d1             	and    ecx,r10d
  40a179:	8d 79 21             	lea    edi,[rcx+0x21]
  40a17c:	89 7d b0             	mov    DWORD PTR [rbp-0x50],edi
  40a17f:	48 f7 df             	neg    rdi
  40a182:	c4 c1 7a 6f 30       	vmovdqu xmm6,XMMWORD PTR [r8]
  40a187:	45 0f b6 d1          	movzx  r10d,r9b
  40a18b:	4c 89 ce             	mov    rsi,r9
  40a18e:	4c 89 c8             	mov    rax,r9
  40a191:	4a 8d 0c 12          	lea    rcx,[rdx+r10*1]
  40a195:	0f b6 c4             	movzx  eax,ah
  40a198:	48 c1 ee 18          	shr    rsi,0x18
  40a19c:	c5 fa 7f 32          	vmovdqu XMMWORD PTR [rdx],xmm6
  40a1a0:	c5 fe 6f 3c 39       	vmovdqu ymm7,YMMWORD PTR [rcx+rdi*1]
  40a1a5:	c5 fe 7f 39          	vmovdqu YMMWORD PTR [rcx],ymm7
  40a1a9:	4c 8b 4b 18          	mov    r9,QWORD PTR [rbx+0x18]
  40a1ad:	48 8b 13             	mov    rdx,QWORD PTR [rbx]
  40a1b0:	48 03 73 08          	add    rsi,QWORD PTR [rbx+0x8]
  40a1b4:	4c 03 53 10          	add    r10,QWORD PTR [rbx+0x10]
  40a1b8:	49 01 c1             	add    r9,rax
  40a1bb:	8b 45 b0             	mov    eax,DWORD PTR [rbp-0x50]
  40a1be:	48 8d 4a 01          	lea    rcx,[rdx+0x1]
  40a1c2:	48 89 73 08          	mov    QWORD PTR [rbx+0x8],rsi
  40a1c6:	48 89 0b             	mov    QWORD PTR [rbx],rcx
  40a1c9:	89 43 20             	mov    DWORD PTR [rbx+0x20],eax
  40a1cc:	48 8b 45 c0          	mov    rax,QWORD PTR [rbp-0x40]
  40a1d0:	4c 89 53 10          	mov    QWORD PTR [rbx+0x10],r10
  40a1d4:	4c 89 4b 18          	mov    QWORD PTR [rbx+0x18],r9
  40a1d8:	0f b6 52 01          	movzx  edx,BYTE PTR [rdx+0x1]
  40a1dc:	4c 8b 04 d0          	mov    r8,QWORD PTR [rax+rdx*8]
  40a1e0:	4c 89 c2             	mov    rdx,r8
  40a1e3:	48 c1 ea 20          	shr    rdx,0x20
  40a1e7:	f7 c2 00 00 02 00    	test   edx,0x20000
  40a1ed:	0f 84 75 fe ff ff    	je     40a068 <heavy_probe::decode_block(heavy_probe::Cursor&, heavy_probe::Entry const*, unsigned long const*, unsigned char const*, unsigned char const*, unsigned char const*, unsigned char*, unsigned char const*)+0x278>
  40a1f3:	8b 0e                	mov    ecx,DWORD PTR [rsi]
  40a1f5:	f7 c2 00 00 01 00    	test   edx,0x10000
  40a1fb:	0f 84 9f 02 00 00    	je     40a4a0 <heavy_probe::decode_block(heavy_probe::Cursor&, heavy_probe::Entry const*, unsigned long const*, unsigned char const*, unsigned char const*, unsigned char const*, unsigned char*, unsigned char const*)+0x6b0>
  40a201:	c4 c1 7a 6f 12       	vmovdqu xmm2,XMMWORD PTR [r10]
  40a206:	44 0f b6 c2          	movzx  r8d,dl
  40a20a:	8b 45 b0             	mov    eax,DWORD PTR [rbp-0x50]
  40a20d:	48 89 d6             	mov    rsi,rdx
  40a210:	4b 8d 0c 01          	lea    rcx,[r9+r8*1]
  40a214:	48 c1 ee 18          	shr    rsi,0x18
  40a218:	0f b6 d6             	movzx  edx,dh
  40a21b:	c4 c1 7a 7f 11       	vmovdqu XMMWORD PTR [r9],xmm2
  40a220:	c5 fe 6f 1c 39       	vmovdqu ymm3,YMMWORD PTR [rcx+rdi*1]
  40a225:	c5 fe 7f 19          	vmovdqu YMMWORD PTR [rcx],ymm3
  40a229:	4c 8b 0b             	mov    r9,QWORD PTR [rbx]
  40a22c:	48 03 73 08          	add    rsi,QWORD PTR [rbx+0x8]
  40a230:	4c 03 43 10          	add    r8,QWORD PTR [rbx+0x10]
  40a234:	48 03 53 18          	add    rdx,QWORD PTR [rbx+0x18]
  40a238:	89 43 20             	mov    DWORD PTR [rbx+0x20],eax
  40a23b:	49 8d 49 01          	lea    rcx,[r9+0x1]
  40a23f:	48 89 73 08          	mov    QWORD PTR [rbx+0x8],rsi
  40a243:	48 8b 45 c0          	mov    rax,QWORD PTR [rbp-0x40]
  40a247:	48 89 0b             	mov    QWORD PTR [rbx],rcx
  40a24a:	4c 89 43 10          	mov    QWORD PTR [rbx+0x10],r8
  40a24e:	48 89 53 18          	mov    QWORD PTR [rbx+0x18],rdx
  40a252:	45 0f b6 49 01       	movzx  r9d,BYTE PTR [r9+0x1]
  40a257:	4e 8b 14 c8          	mov    r10,QWORD PTR [rax+r9*8]
  40a25b:	4d 89 d1             	mov    r9,r10
  40a25e:	49 c1 e9 20          	shr    r9,0x20
  40a262:	41 f7 c1 00 00 02 00 	test   r9d,0x20000
  40a269:	0f 84 f9 fd ff ff    	je     40a068 <heavy_probe::decode_block(heavy_probe::Cursor&, heavy_probe::Entry const*, unsigned long const*, unsigned char const*, unsigned char const*, unsigned char const*, unsigned char*, unsigned char const*)+0x278>
  40a26f:	8b 0e                	mov    ecx,DWORD PTR [rsi]
  40a271:	41 f7 c1 00 00 01 00 	test   r9d,0x10000
  40a278:	75 0e                	jne    40a288 <heavy_probe::decode_block(heavy_probe::Cursor&, heavy_probe::Entry const*, unsigned long const*, unsigned char const*, unsigned char const*, unsigned char const*, unsigned char*, unsigned char const*)+0x498>
  40a27a:	89 c8                	mov    eax,ecx
  40a27c:	44 21 d0             	and    eax,r10d
  40a27f:	8d 78 21             	lea    edi,[rax+0x21]
  40a282:	89 7d b0             	mov    DWORD PTR [rbp-0x50],edi
  40a285:	48 f7 df             	neg    rdi
  40a288:	c4 c1 7a 6f 20       	vmovdqu xmm4,XMMWORD PTR [r8]
  40a28d:	45 0f b6 d1          	movzx  r10d,r9b
  40a291:	4c 89 ce             	mov    rsi,r9
  40a294:	4a 8d 0c 12          	lea    rcx,[rdx+r10*1]
  40a298:	48 c1 ee 18          	shr    rsi,0x18
  40a29c:	c5 fa 7f 22          	vmovdqu XMMWORD PTR [rdx],xmm4
  40a2a0:	c5 fe 6f 2c 39       	vmovdqu ymm5,YMMWORD PTR [rcx+rdi*1]
  40a2a5:	c5 fe 7f 29          	vmovdqu YMMWORD PTR [rcx],ymm5
  40a2a9:	48 8b 03             	mov    rax,QWORD PTR [rbx]
  40a2ac:	4c 8b 43 10          	mov    r8,QWORD PTR [rbx+0x10]
  40a2b0:	48 03 73 08          	add    rsi,QWORD PTR [rbx+0x8]
  40a2b4:	48 8d 48 01          	lea    rcx,[rax+0x1]
  40a2b8:	4c 89 c8             	mov    rax,r9
  40a2bb:	4d 01 d0             	add    r8,r10
  40a2be:	48 89 73 08          	mov    QWORD PTR [rbx+0x8],rsi
  40a2c2:	0f b6 fc             	movzx  edi,ah
  40a2c5:	8b 45 b0             	mov    eax,DWORD PTR [rbp-0x50]
  40a2c8:	48 03 7b 18          	add    rdi,QWORD PTR [rbx+0x18]
  40a2cc:	48 89 0b             	mov    QWORD PTR [rbx],rcx
  40a2cf:	4c 89 43 10          	mov    QWORD PTR [rbx+0x10],r8
  40a2d3:	48 89 7b 18          	mov    QWORD PTR [rbx+0x18],rdi
  40a2d7:	89 43 20             	mov    DWORD PTR [rbx+0x20],eax
  40a2da:	49 39 cb             	cmp    r11,rcx
  40a2dd:	0f 87 e5 fd ff ff    	ja     40a0c8 <heavy_probe::decode_block(heavy_probe::Cursor&, heavy_probe::Entry const*, unsigned long const*, unsigned char const*, unsigned char const*, unsigned char const*, unsigned char*, unsigned char const*)+0x2d8>
  40a2e3:	e9 80 fd ff ff       	jmp    40a068 <heavy_probe::decode_block(heavy_probe::Cursor&, heavy_probe::Entry const*, unsigned long const*, unsigned char const*, unsigned char const*, unsigned char const*, unsigned char*, unsigned char const*)+0x278>
  40a2e8:	0f 1f 84 00 00 00 00 	nop    DWORD PTR [rax+rax*1+0x0]
  40a2ef:	00
  40a2f0:	44 8b 53 20          	mov    r10d,DWORD PTR [rbx+0x20]
  40a2f4:	e9 40 fc ff ff       	jmp    409f39 <heavy_probe::decode_block(heavy_probe::Cursor&, heavy_probe::Entry const*, unsigned long const*, unsigned char const*, unsigned char const*, unsigned char const*, unsigned char*, unsigned char const*)+0x149>
  40a2f9:	45 89 da             	mov    r10d,r11d
  40a2fc:	45 21 ca             	and    r10d,r9d
  40a2ff:	45 8d 42 21          	lea    r8d,[r10+0x21]
  40a303:	4d 89 c2             	mov    r10,r8
  40a306:	4c 39 c2             	cmp    rdx,r8
  40a309:	0f 82 59 fd ff ff    	jb     40a068 <heavy_probe::decode_block(heavy_probe::Cursor&, heavy_probe::Entry const*, unsigned long const*, unsigned char const*, unsigned char const*, unsigned char const*, unsigned char*, unsigned char const*)+0x278>
  40a30f:	4c 89 c6             	mov    rsi,r8
  40a312:	48 f7 de             	neg    rsi
  40a315:	48 89 75 88          	mov    QWORD PTR [rbp-0x78],rsi
  40a319:	e9 ca fc ff ff       	jmp    409fe8 <heavy_probe::decode_block(heavy_probe::Cursor&, heavy_probe::Entry const*, unsigned long const*, unsigned char const*, unsigned char const*, unsigned char const*, unsigned char*, unsigned char const*)+0x1f8>
  40a31e:	66 90                	xchg   ax,ax
  40a320:	48 8b 73 08          	mov    rsi,QWORD PTR [rbx+0x8]
  40a324:	4d 89 ee             	mov    r14,r13
  40a327:	4c 8b 43 10          	mov    r8,QWORD PTR [rbx+0x10]
  40a32b:	49 39 f6             	cmp    r14,rsi
  40a32e:	0f 85 72 fd ff ff    	jne    40a0a6 <heavy_probe::decode_block(heavy_probe::Cursor&, heavy_probe::Entry const*, unsigned long const*, unsigned char const*, unsigned char const*, unsigned char const*, unsigned char*, unsigned char const*)+0x2b6>
  40a334:	48 8b 7b 18          	mov    rdi,QWORD PTR [rbx+0x18]
  40a338:	48 8b 45 80          	mov    rax,QWORD PTR [rbp-0x80]
  40a33c:	4d 29 c7             	sub    r15,r8
  40a33f:	48 29 f8             	sub    rax,rdi
  40a342:	4c 39 f8             	cmp    rax,r15
  40a345:	0f 8c 5b fd ff ff    	jl     40a0a6 <heavy_probe::decode_block(heavy_probe::Cursor&, heavy_probe::Entry const*, unsigned long const*, unsigned char const*, unsigned char const*, unsigned char const*, unsigned char*, unsigned char const*)+0x2b6>
  40a34b:	4c 89 fa             	mov    rdx,r15
  40a34e:	4c 89 c6             	mov    rsi,r8
  40a351:	e8 1a 6d ff ff       	call   401070 <_init+0x70>
  40a356:	4c 01 7b 18          	add    QWORD PTR [rbx+0x18],r15
  40a35a:	b8 01 00 00 00       	mov    eax,0x1
  40a35f:	e9 44 fd ff ff       	jmp    40a0a8 <heavy_probe::decode_block(heavy_probe::Cursor&, heavy_probe::Entry const*, unsigned long const*, unsigned char const*, unsigned char const*, unsigned char const*, unsigned char*, unsigned char const*)+0x2b8>
  40a364:	4d 89 ee             	mov    r14,r13
  40a367:	c5 f8 77             	vzeroupper
  40a36a:	eb bb                	jmp    40a327 <heavy_probe::decode_block(heavy_probe::Cursor&, heavy_probe::Entry const*, unsigned long const*, unsigned char const*, unsigned char const*, unsigned char const*, unsigned char*, unsigned char const*)+0x537>
  40a36c:	8b 06                	mov    eax,DWORD PTR [rsi]
  40a36e:	41 f7 c3 00 00 01 00 	test   r11d,0x10000
  40a375:	75 0a                	jne    40a381 <heavy_probe::decode_block(heavy_probe::Cursor&, heavy_probe::Entry const*, unsigned long const*, unsigned char const*, unsigned char const*, unsigned char const*, unsigned char*, unsigned char const*)+0x591>
  40a377:	23 45 90             	and    eax,DWORD PTR [rbp-0x70]
  40a37a:	44 8d 40 21          	lea    r8d,[rax+0x21]
  40a37e:	4d 89 c2             	mov    r10,r8
  40a381:	4c 39 c2             	cmp    rdx,r8
  40a384:	0f 82 de fc ff ff    	jb     40a068 <heavy_probe::decode_block(heavy_probe::Cursor&, heavy_probe::Entry const*, unsigned long const*, unsigned char const*, unsigned char const*, unsigned char const*, unsigned char*, unsigned char const*)+0x278>
  40a38a:	41 0f b6 c3          	movzx  eax,r11b
  40a38e:	c4 c1 7a 6f 09       	vmovdqu xmm1,XMMWORD PTR [r9]
  40a393:	48 8d 0c 07          	lea    rcx,[rdi+rax*1]
  40a397:	48 89 ce             	mov    rsi,rcx
  40a39a:	c5 fa 7f 0f          	vmovdqu XMMWORD PTR [rdi],xmm1
  40a39e:	4c 29 c6             	sub    rsi,r8
  40a3a1:	c5 fe 6f 26          	vmovdqu ymm4,YMMWORD PTR [rsi]
  40a3a5:	c5 fe 7f 21          	vmovdqu YMMWORD PTR [rcx],ymm4
  40a3a9:	48 8b 7b 10          	mov    rdi,QWORD PTR [rbx+0x10]
  40a3ad:	48 8b 33             	mov    rsi,QWORD PTR [rbx]
  40a3b0:	4c 8b 4b 18          	mov    r9,QWORD PTR [rbx+0x18]
  40a3b4:	44 89 53 20          	mov    DWORD PTR [rbx+0x20],r10d
  40a3b8:	48 01 c7             	add    rdi,rax
  40a3bb:	4c 89 d8             	mov    rax,r11
  40a3be:	48 89 75 90          	mov    QWORD PTR [rbp-0x70],rsi
  40a3c2:	48 8d 4e 01          	lea    rcx,[rsi+0x1]
  40a3c6:	0f b6 c4             	movzx  eax,ah
  40a3c9:	4c 89 de             	mov    rsi,r11
  40a3cc:	48 89 7b 10          	mov    QWORD PTR [rbx+0x10],rdi
  40a3d0:	49 01 c1             	add    r9,rax
  40a3d3:	48 8b 45 90          	mov    rax,QWORD PTR [rbp-0x70]
  40a3d7:	48 c1 ee 18          	shr    rsi,0x18
  40a3db:	48 03 73 08          	add    rsi,QWORD PTR [rbx+0x8]
  40a3df:	48 89 0b             	mov    QWORD PTR [rbx],rcx
  40a3e2:	48 89 73 08          	mov    QWORD PTR [rbx+0x8],rsi
  40a3e6:	48 89 7d 88          	mov    QWORD PTR [rbp-0x78],rdi
  40a3ea:	48 8b 7d c0          	mov    rdi,QWORD PTR [rbp-0x40]
  40a3ee:	4c 89 4b 18          	mov    QWORD PTR [rbx+0x18],r9
  40a3f2:	0f b6 40 01          	movzx  eax,BYTE PTR [rax+0x1]
  40a3f6:	4c 8b 1c c7          	mov    r11,QWORD PTR [rdi+rax*8]
  40a3fa:	4c 89 d8             	mov    rax,r11
  40a3fd:	48 c1 e8 20          	shr    rax,0x20
  40a401:	a9 00 00 02 00       	test   eax,0x20000
  40a406:	0f 84 5c fc ff ff    	je     40a068 <heavy_probe::decode_block(heavy_probe::Cursor&, heavy_probe::Entry const*, unsigned long const*, unsigned char const*, unsigned char const*, unsigned char const*, unsigned char*, unsigned char const*)+0x278>
  40a40c:	8b 3e                	mov    edi,DWORD PTR [rsi]
  40a40e:	a9 00 00 01 00       	test   eax,0x10000
  40a413:	75 16                	jne    40a42b <heavy_probe::decode_block(heavy_probe::Cursor&, heavy_probe::Entry const*, unsigned long const*, unsigned char const*, unsigned char const*, unsigned char const*, unsigned char*, unsigned char const*)+0x63b>
  40a415:	44 21 df             	and    edi,r11d
  40a418:	41 89 f8             	mov    r8d,edi
  40a41b:	41 83 c0 21          	add    r8d,0x21
  40a41f:	4d 89 c2             	mov    r10,r8
  40a422:	4c 39 c2             	cmp    rdx,r8
  40a425:	0f 82 3d fc ff ff    	jb     40a068 <heavy_probe::decode_block(heavy_probe::Cursor&, heavy_probe::Entry const*, unsigned long const*, unsigned char const*, unsigned char const*, unsigned char const*, unsigned char*, unsigned char const*)+0x278>
  40a42b:	44 0f b6 d8          	movzx  r11d,al
  40a42f:	48 8b 7d 88          	mov    rdi,QWORD PTR [rbp-0x78]
  40a433:	c5 fa 7e 1d 45 ee 1e 	vmovq  xmm3,QWORD PTR [rip+0x1eee45]        # 5f9280 <heavy_probe::book_a+0x8c0>
  40a43a:	00
  40a43b:	4b 8d 0c 19          	lea    rcx,[r9+r11*1]
  40a43f:	c4 c1 f9 6e d3       	vmovq  xmm2,r11
  40a444:	c5 fa 6f 2f          	vmovdqu xmm5,XMMWORD PTR [rdi]
  40a448:	48 89 ce             	mov    rsi,rcx
  40a44b:	48 89 c7             	mov    rdi,rax
  40a44e:	0f b6 c4             	movzx  eax,ah
  40a451:	4c 29 c6             	sub    rsi,r8
  40a454:	48 c1 ef 18          	shr    rdi,0x18
  40a458:	c4 c1 7a 7f 29       	vmovdqu XMMWORD PTR [r9],xmm5
  40a45d:	c5 fe 6f 0e          	vmovdqu ymm1,YMMWORD PTR [rsi]
  40a461:	c4 e3 e1 22 c7 01    	vpinsrq xmm0,xmm3,rdi,0x1
  40a467:	c5 fe 7f 09          	vmovdqu YMMWORD PTR [rcx],ymm1
  40a46b:	48 8b 33             	mov    rsi,QWORD PTR [rbx]
  40a46e:	c4 e3 e9 22 c8 01    	vpinsrq xmm1,xmm2,rax,0x1
  40a474:	c4 e3 7d 38 c1 01    	vinserti128 ymm0,ymm0,xmm1,0x1
  40a47a:	c5 fd d4 03          	vpaddq ymm0,ymm0,YMMWORD PTR [rbx]
  40a47e:	44 89 53 20          	mov    DWORD PTR [rbx+0x20],r10d
  40a482:	48 8d 4e 01          	lea    rcx,[rsi+0x1]
  40a486:	48 8b 73 08          	mov    rsi,QWORD PTR [rbx+0x8]
  40a48a:	c5 fe 7f 03          	vmovdqu YMMWORD PTR [rbx],ymm0
  40a48e:	48 01 fe             	add    rsi,rdi
  40a491:	48 39 4d b0          	cmp    QWORD PTR [rbp-0x50],rcx
  40a495:	0f 87 6c fa ff ff    	ja     409f07 <heavy_probe::decode_block(heavy_probe::Cursor&, heavy_probe::Entry const*, unsigned long const*, unsigned char const*, unsigned char const*, unsigned char const*, unsigned char*, unsigned char const*)+0x117>
  40a49b:	e9 c8 fb ff ff       	jmp    40a068 <heavy_probe::decode_block(heavy_probe::Cursor&, heavy_probe::Entry const*, unsigned long const*, unsigned char const*, unsigned char const*, unsigned char const*, unsigned char*, unsigned char const*)+0x278>
  40a4a0:	44 21 c1             	and    ecx,r8d
  40a4a3:	8d 79 21             	lea    edi,[rcx+0x21]
  40a4a6:	89 7d b0             	mov    DWORD PTR [rbp-0x50],edi
  40a4a9:	48 f7 df             	neg    rdi
  40a4ac:	e9 50 fd ff ff       	jmp    40a201 <heavy_probe::decode_block(heavy_probe::Cursor&, heavy_probe::Entry const*, unsigned long const*, unsigned char const*, unsigned char const*, unsigned char const*, unsigned char*, unsigned char const*)+0x411>

Disassembly of section __libc_freeres_fn:

Disassembly of section .fini:
