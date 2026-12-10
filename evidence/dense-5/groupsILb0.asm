
bench-heavy-register:     file format elf64-x86-64


Disassembly of section .init:

Disassembly of section .plt:

Disassembly of section .text:

0000000000409cc0 <void heavy_probe::groups<false>(heavy_probe::Cursor&, unsigned char const*, unsigned long const*, unsigned long) [clone .isra.0]>:
  409cc0:	55                   	push   rbp
  409cc1:	49 89 f2             	mov    r10,rsi
  409cc4:	48 89 d6             	mov    rsi,rdx
  409cc7:	48 89 f8             	mov    rax,rdi
  409cca:	48 8b 48 18          	mov    rcx,QWORD PTR [rax+0x18]
  409cce:	44 8b 58 20          	mov    r11d,DWORD PTR [rax+0x20]
  409cd2:	48 89 e5             	mov    rbp,rsp
  409cd5:	41 55                	push   r13
  409cd7:	41 54                	push   r12
  409cd9:	53                   	push   rbx
  409cda:	48 8b 17             	mov    rdx,QWORD PTR [rdi]
  409cdd:	4c 8b 47 08          	mov    r8,QWORD PTR [rdi+0x8]
  409ce1:	48 8b 7f 10          	mov    rdi,QWORD PTR [rdi+0x10]
  409ce5:	4c 39 d2             	cmp    rdx,r10
  409ce8:	0f 83 83 00 00 00    	jae    409d71 <void heavy_probe::groups<false>(heavy_probe::Cursor&, unsigned char const*, unsigned long const*, unsigned long) [clone .isra.0]+0xb1>
  409cee:	44 0f b6 0a          	movzx  r9d,BYTE PTR [rdx]
  409cf2:	4e 8b 0c ce          	mov    r9,QWORD PTR [rsi+r9*8]
  409cf6:	4c 89 cb             	mov    rbx,r9
  409cf9:	48 c1 eb 20          	shr    rbx,0x20
  409cfd:	f7 c3 00 00 02 00    	test   ebx,0x20000
  409d03:	0f 84 df 00 00 00    	je     409de8 <void heavy_probe::groups<false>(heavy_probe::Cursor&, unsigned char const*, unsigned long const*, unsigned long) [clone .isra.0]+0x128>
  409d09:	45 23 08             	and    r9d,DWORD PTR [r8]
  409d0c:	44 0f b6 e3          	movzx  r12d,bl
  409d10:	c5 fa 6f 07          	vmovdqu xmm0,XMMWORD PTR [rdi]
  409d14:	41 83 c1 21          	add    r9d,0x21
  409d18:	f7 c3 00 00 01 00    	test   ebx,0x10000
  409d1e:	4e 8d 2c 21          	lea    r13,[rcx+r12*1]
  409d22:	45 0f 44 d9          	cmove  r11d,r9d
  409d26:	c5 fa 7f 01          	vmovdqu XMMWORD PTR [rcx],xmm0
  409d2a:	4c 01 e7             	add    rdi,r12
  409d2d:	45 89 d9             	mov    r9d,r11d
  409d30:	49 f7 d9             	neg    r9
  409d33:	c4 81 7e 6f 4c 0d 00 	vmovdqu ymm1,YMMWORD PTR [r13+r9*1+0x0]
  409d3a:	c4 c1 7e 7f 4d 00    	vmovdqu YMMWORD PTR [r13+0x0],ymm1
  409d40:	49 89 dd             	mov    r13,rbx
  409d43:	0f b6 df             	movzx  ebx,bh
  409d46:	48 01 d9             	add    rcx,rbx
  409d49:	0f b6 5a 01          	movzx  ebx,BYTE PTR [rdx+0x1]
  409d4d:	49 c1 ed 18          	shr    r13,0x18
  409d51:	4d 01 e8             	add    r8,r13
  409d54:	4c 8b 24 de          	mov    r12,QWORD PTR [rsi+rbx*8]
  409d58:	4c 89 e3             	mov    rbx,r12
  409d5b:	48 c1 eb 20          	shr    rbx,0x20
  409d5f:	f7 c3 00 00 02 00    	test   ebx,0x20000
  409d65:	0f 85 85 00 00 00    	jne    409df0 <void heavy_probe::groups<false>(heavy_probe::Cursor&, unsigned char const*, unsigned long const*, unsigned long) [clone .isra.0]+0x130>
  409d6b:	48 ff c2             	inc    rdx
  409d6e:	c5 f8 77             	vzeroupper
  409d71:	5b                   	pop    rbx
  409d72:	48 89 10             	mov    QWORD PTR [rax],rdx
  409d75:	41 5c                	pop    r12
  409d77:	4c 89 40 08          	mov    QWORD PTR [rax+0x8],r8
  409d7b:	41 5d                	pop    r13
  409d7d:	5d                   	pop    rbp
  409d7e:	48 89 78 10          	mov    QWORD PTR [rax+0x10],rdi
  409d82:	48 89 48 18          	mov    QWORD PTR [rax+0x18],rcx
  409d86:	44 89 58 20          	mov    DWORD PTR [rax+0x20],r11d
  409d8a:	c3                   	ret
  409d8b:	0f 1f 44 00 00       	nop    DWORD PTR [rax+rax*1+0x0]
  409d90:	45 8b 28             	mov    r13d,DWORD PTR [r8]
  409d93:	f7 c3 00 00 01 00    	test   ebx,0x10000
  409d99:	75 0d                	jne    409da8 <void heavy_probe::groups<false>(heavy_probe::Cursor&, unsigned char const*, unsigned long const*, unsigned long) [clone .isra.0]+0xe8>
  409d9b:	45 21 e5             	and    r13d,r12d
  409d9e:	45 8d 4d 21          	lea    r9d,[r13+0x21]
  409da2:	4d 89 cb             	mov    r11,r9
  409da5:	49 f7 d9             	neg    r9
  409da8:	c5 fa 6f 37          	vmovdqu xmm6,XMMWORD PTR [rdi]
  409dac:	44 0f b6 e3          	movzx  r12d,bl
  409db0:	48 83 c2 04          	add    rdx,0x4
  409db4:	4e 8d 2c 21          	lea    r13,[rcx+r12*1]
  409db8:	4c 01 e7             	add    rdi,r12
  409dbb:	c5 fa 7f 31          	vmovdqu XMMWORD PTR [rcx],xmm6
  409dbf:	c4 81 7e 6f 7c 0d 00 	vmovdqu ymm7,YMMWORD PTR [r13+r9*1+0x0]
  409dc6:	49 89 d9             	mov    r9,rbx
  409dc9:	0f b6 df             	movzx  ebx,bh
  409dcc:	49 c1 e9 18          	shr    r9,0x18
  409dd0:	48 01 d9             	add    rcx,rbx
  409dd3:	c4 c1 7e 7f 7d 00    	vmovdqu YMMWORD PTR [r13+0x0],ymm7
  409dd9:	4d 01 c8             	add    r8,r9
  409ddc:	49 39 d2             	cmp    r10,rdx
  409ddf:	0f 87 09 ff ff ff    	ja     409cee <void heavy_probe::groups<false>(heavy_probe::Cursor&, unsigned char const*, unsigned long const*, unsigned long) [clone .isra.0]+0x2e>
  409de5:	0f 1f 00             	nop    DWORD PTR [rax]
  409de8:	c5 f8 77             	vzeroupper
  409deb:	eb 84                	jmp    409d71 <void heavy_probe::groups<false>(heavy_probe::Cursor&, unsigned char const*, unsigned long const*, unsigned long) [clone .isra.0]+0xb1>
  409ded:	0f 1f 00             	nop    DWORD PTR [rax]
  409df0:	45 8b 28             	mov    r13d,DWORD PTR [r8]
  409df3:	f7 c3 00 00 01 00    	test   ebx,0x10000
  409df9:	74 55                	je     409e50 <void heavy_probe::groups<false>(heavy_probe::Cursor&, unsigned char const*, unsigned long const*, unsigned long) [clone .isra.0]+0x190>
  409dfb:	44 0f b6 e3          	movzx  r12d,bl
  409dff:	c5 fa 6f 17          	vmovdqu xmm2,XMMWORD PTR [rdi]
  409e03:	4e 8d 2c 21          	lea    r13,[rcx+r12*1]
  409e07:	4c 01 e7             	add    rdi,r12
  409e0a:	c5 fa 7f 11          	vmovdqu XMMWORD PTR [rcx],xmm2
  409e0e:	c4 81 7e 6f 5c 0d 00 	vmovdqu ymm3,YMMWORD PTR [r13+r9*1+0x0]
  409e15:	c4 c1 7e 7f 5d 00    	vmovdqu YMMWORD PTR [r13+0x0],ymm3
  409e1b:	49 89 dd             	mov    r13,rbx
  409e1e:	0f b6 df             	movzx  ebx,bh
  409e21:	48 01 d9             	add    rcx,rbx
  409e24:	0f b6 5a 02          	movzx  ebx,BYTE PTR [rdx+0x2]
  409e28:	49 c1 ed 18          	shr    r13,0x18
  409e2c:	4d 01 e8             	add    r8,r13
  409e2f:	4c 8b 24 de          	mov    r12,QWORD PTR [rsi+rbx*8]
  409e33:	4c 89 e3             	mov    rbx,r12
  409e36:	48 c1 eb 20          	shr    rbx,0x20
  409e3a:	f7 c3 00 00 02 00    	test   ebx,0x20000
  409e40:	75 1e                	jne    409e60 <void heavy_probe::groups<false>(heavy_probe::Cursor&, unsigned char const*, unsigned long const*, unsigned long) [clone .isra.0]+0x1a0>
  409e42:	48 83 c2 02          	add    rdx,0x2
  409e46:	c5 f8 77             	vzeroupper
  409e49:	e9 23 ff ff ff       	jmp    409d71 <void heavy_probe::groups<false>(heavy_probe::Cursor&, unsigned char const*, unsigned long const*, unsigned long) [clone .isra.0]+0xb1>
  409e4e:	66 90                	xchg   ax,ax
  409e50:	45 21 e5             	and    r13d,r12d
  409e53:	45 8d 4d 21          	lea    r9d,[r13+0x21]
  409e57:	4d 89 cb             	mov    r11,r9
  409e5a:	49 f7 d9             	neg    r9
  409e5d:	eb 9c                	jmp    409dfb <void heavy_probe::groups<false>(heavy_probe::Cursor&, unsigned char const*, unsigned long const*, unsigned long) [clone .isra.0]+0x13b>
  409e5f:	90                   	nop
  409e60:	45 8b 28             	mov    r13d,DWORD PTR [r8]
  409e63:	f7 c3 00 00 01 00    	test   ebx,0x10000
  409e69:	75 0d                	jne    409e78 <void heavy_probe::groups<false>(heavy_probe::Cursor&, unsigned char const*, unsigned long const*, unsigned long) [clone .isra.0]+0x1b8>
  409e6b:	45 21 e5             	and    r13d,r12d
  409e6e:	45 8d 4d 21          	lea    r9d,[r13+0x21]
  409e72:	4d 89 cb             	mov    r11,r9
  409e75:	49 f7 d9             	neg    r9
  409e78:	44 0f b6 e3          	movzx  r12d,bl
  409e7c:	c5 fa 6f 27          	vmovdqu xmm4,XMMWORD PTR [rdi]
  409e80:	4e 8d 2c 21          	lea    r13,[rcx+r12*1]
  409e84:	4c 01 e7             	add    rdi,r12
  409e87:	c5 fa 7f 21          	vmovdqu XMMWORD PTR [rcx],xmm4
  409e8b:	c4 81 7e 6f 6c 0d 00 	vmovdqu ymm5,YMMWORD PTR [r13+r9*1+0x0]
  409e92:	c4 c1 7e 7f 6d 00    	vmovdqu YMMWORD PTR [r13+0x0],ymm5
  409e98:	49 89 dd             	mov    r13,rbx
  409e9b:	0f b6 df             	movzx  ebx,bh
  409e9e:	48 01 d9             	add    rcx,rbx
  409ea1:	0f b6 5a 03          	movzx  ebx,BYTE PTR [rdx+0x3]
  409ea5:	49 c1 ed 18          	shr    r13,0x18
  409ea9:	4d 01 e8             	add    r8,r13
  409eac:	4c 8b 24 de          	mov    r12,QWORD PTR [rsi+rbx*8]
  409eb0:	4c 89 e3             	mov    rbx,r12
  409eb3:	48 c1 eb 20          	shr    rbx,0x20
  409eb7:	f7 c3 00 00 02 00    	test   ebx,0x20000
  409ebd:	0f 85 cd fe ff ff    	jne    409d90 <void heavy_probe::groups<false>(heavy_probe::Cursor&, unsigned char const*, unsigned long const*, unsigned long) [clone .isra.0]+0xd0>
  409ec3:	48 83 c2 03          	add    rdx,0x3
  409ec7:	c5 f8 77             	vzeroupper
  409eca:	e9 a2 fe ff ff       	jmp    409d71 <void heavy_probe::groups<false>(heavy_probe::Cursor&, unsigned char const*, unsigned long const*, unsigned long) [clone .isra.0]+0xb1>

Disassembly of section __libc_freeres_fn:

Disassembly of section .fini:
